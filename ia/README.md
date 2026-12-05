# IA do FitoSfera: "o vaso precisa de água?"

Pipeline de dados, treino, otimização e exportação do modelo que roda **no ESP32** (pasta `../firmware/`).
O nó acumula, desde a última rega registrada no app, o índice de secagem da proposta (soma do VPD) e os demais
atributos, roda uma floresta aleatória podada e quantizada e envia a chance de o vaso precisar de água no byte
19 do pacote BLE. O app (`../aplicativo/`) mostra a chance, avisa acima do limiar e, ao registrar uma rega,
manda o comando `03`, que zera o índice no nó.

## Como rodar

```bash
cd ia
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python baixar_clima.py        # ERA5 horário de Teresina (Open-Meteo) -> dados/clima_teresina.csv
.venv/bin/python simulador.py           # balanço hídrico de 18 vasos -> dados/amostras.csv (rótulos)
.venv/bin/python treinar.py             # validação por vaso e por ano -> resultados/, modelos/  (~3 min)
.venv/bin/python avaliar_campanha.py    # teste fora da distribuição na campanha real -> resultados/campanha.*
.venv/bin/python exportar.py            # cabeçalhos C -> ../firmware/include/
```

`dados/clima_teresina.csv` já está no repositório (o download só é preciso para outro período). `amostras.csv`
e `floresta_antes.pkl` são regenerados pelos scripts e ficam fora do git.

## Arquivos

| Arquivo | O que faz |
|---|---|
| `atributos.py` | VPD (Tetens) e os 6 atributos, acumulados passo a passo. **Espelhado** em `../firmware/include/indice_secagem.h`. |
| `baixar_clima.py` | Baixa temperatura, umidade e radiação horárias (2023-01 a 2025-11, 25.560 h). |
| `simulador.py` | Gera os rótulos: ET0 de Penman-Monteith (FAO-56), Kc·Ks, vaso coberto. 18 vasos = 3 volumes × 3 substratos × 2 exposições. O jardineiro simulado rega cedo em 30 % dos ciclos e atrasado (0 a 18 h) nos demais. |
| `quantizar.py` | Floresta em formato plano; versão quantizada (atributos/limiares int16, folhas uint8) prevista exatamente como no chip. |
| `treinar.py` | Compara regra fixa, regra personalizada, regressão logística, floresta "antes" e floresta "depois" com GroupKFold por vaso (6 dobras) e por ano (3 dobras). |
| `avaliar_campanha.py` | Roda o modelo embarcado sobre as 24 h da campanha da AP2 (`../dados/mensagens_limpo.csv`). |
| `exportar.py` | Gera `modelo_rega.h`, `modelo_rega_antes.h` e `vetores_teste.h`. |

## Rótulos: o que é simulado

Não há medida de umidade do substrato no protótipo, então o rótulo vem de um modelo físico de vaso alimentado
por clima real. É 1 quando a planta já gastou metade da água disponível (fração p = 0,5 do FAO-56, onde começa
o estresse). Isso deixa claro o limite do resultado: o modelo aprende a reproduzir o simulador, não uma planta
real. Validar com vasos reais (pesagem ou sensor capacitivo de solo) é o próximo passo.

## Resultados (validação por vaso, 460.080 amostras horárias, 11,4 % positivas)

| Candidato | Acurácia | Precisão | Revocação | F1 (± dp entre dobras) |
|---|---|---|---|---|
| Regra fixa (soma do VPD ≥ limiar) | 0,649 | 0,179 | 0,578 | 0,273 ± 0,148 |
| Regra personalizada (índice relativo ≥ limiar) | 0,888 | 0,507 | 0,693 | 0,586 ± 0,100 |
| Regressão logística (6 atributos) | 0,876 | 0,471 | 0,668 | 0,553 ± 0,106 |
| Floresta antes (30 árv., prof. 10, float32, 6 atributos) | 0,868 | 0,434 | 0,509 | 0,469 ± 0,123 |
| Floresta depois (8 árv., prof. 5, 3 atributos, int16/uint8) | 0,888 | 0,508 | 0,632 | 0,563 ± 0,086 |

- O que mais pesa é saber o ritmo de secagem do vaso. Só com clima, nenhum modelo passa de F1 ≈ 0,31 num vaso
  que não viu. O atributo `indice_rel` (índice atual ÷ média do índice nas últimas regas registradas) quase dobra
  o F1. É uma personalização calculada no próprio nó, sem nenhum dado sair dele.
- A floresta grande decora os vasos de treino: F1 0,469 por vaso contra 0,563 da podada. A validação por ano
  (vasos repetidos entre treino e teste) daria 0,585 à podada e esconderia esse vazamento.
- A quantização não mudou nenhuma métrica: podada em float e podada quantizada dão a mesma matriz, com 1 amostra
  de diferença em 460 mil.
- A regra personalizada fica a 0,02 de F1 da floresta, com mais revocação e mais alertas desnecessários. A
  floresta foi mantida no chip porque dá uma probabilidade graduada, e não só "sim ou não", e porque fica
  aberta a novos atributos. Ver o relatório da AP3.

Campanha real (24 h, fora da distribuição): nenhum dos 18 vasos simulados chegou a precisar de água com o clima
medido, mas o modelo deu um alerta em 23,7 h (chance de 38 %). O DHT11 ao sol chegou a 44,4 °C, acima de tudo o
que o treino viu (máx. 40,8 °C), e sem histórico de regas vale a referência inicial de 60 kPa·h.
