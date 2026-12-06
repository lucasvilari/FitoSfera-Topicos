# FitoSfera: nó sensor, IA embarcada e aplicativo

Protótipo de nó sensor IoT para monitoramento de condições ambientais de cultivo, desenvolvido para a disciplina
de Tópicos em Sistemas Computacionais — UFPI.

Um ESP32 mede temperatura, umidade relativa do ar e luminosidade e as envia por Bluetooth Low Energy (BLE) ao
aplicativo FitoSfera no celular. Desde a AP3, o próprio nó roda um modelo de IA que estima a chance de o vaso
já precisar de água, a partir do índice de secagem (soma do déficit de pressão de vapor) desde a última rega
registrada no app.

---

## Estrutura

```
FitoSfera-Topicos/
├── firmware/      firmware do nó (PlatformIO); é o que o app usa. Contrato BLE em firmware/README.md
├── ia/            pipeline de dados, simulador de rótulos, treino, otimização e exportação do modelo
├── aplicativo/    app FitoSfera (React Native/Expo); ver aplicativo/README.md
├── gravador/      central BLE em Python que grava campanhas no notebook (AP2)
├── dados/         CSV da campanha de 24 h da AP2, limpar.py e grafico.py
├── ensaios/       evidências dos ensaios da AP2; RESULTADOS.md resume
├── ensaios-ap3/   benchmark no chip, campanha de 8 h e teste do app com o nó (AP3)
├── docs/          fontes LaTeX do relatório da AP2
└── docs-ap3/      fontes LaTeX e PDF do relatório da AP3 (AP3_eq02_relatorio.pdf)
```

O firmware fica sempre em `firmware/`, na raiz, e não dentro de `aplicativo/`. O firmware não tem credenciais:
o BLE não usa senha de rede nem *broker*, então não há `secrets.h` nem `secrets.example.h`.

## Hardware

- **ESP32 DevKit V1** (ESP32-WROOM-32), CPU a 80 MHz, alimentado por carregador USB de 5 V.
- **DHT11** (GPIO18): temperatura e umidade relativa.
- **BH1750 / GY-302** (I2C, SDA 21, SCL 22, endereço 0x23): luminosidade até ~120 mil lux (MTreg = 31).

Ligações em [`firmware/intrucoes_montagem.md`](firmware/intrucoes_montagem.md). Orçamento de corrente, decisões
de implementação e limitações em [`firmware/README.md`](firmware/README.md).

## Como as partes conversam

1. O nó mede a cada **1 min** (e quando o app pede) e notifica um pacote de **20 bytes**: sequência, id do
   reinício, luz acumulada, segundos sem confirmação, temperatura, umidade, luz e a **chance de precisar de
   água** (0 a 100 %, ou `0xFF` antes da primeira rega registrada).
2. O app confirma cada pacote (`02 seq`), guarda a leitura, soma a luz do dia e, se a chance passar do limiar
   do modelo (32 %), avisa "provavelmente precisa de água", uma vez por ciclo.
3. Quando a pessoa registra uma rega de agora, o app escreve `03` e o nó zera o índice de secagem. O histórico
   das últimas 3 regas dá ao modelo o ritmo de secagem daquele vaso.

## Rodando cada parte

| Parte | Comandos |
|---|---|
| Firmware | `cd firmware && pio run -t upload && pio device monitor` |
| Benchmark do modelo no chip | `cd firmware && pio run -e benchmark -t upload && pio device monitor` |
| IA (treino e exportação) | ver [`ia/README.md`](ia/README.md) |
| Aplicativo | `cd aplicativo && npm ci && npm run typecheck && npx jest --ci`; build em `aplicativo/README.md` |
| Gravador (campanha no PC) | ver [`gravador/README.md`](gravador/README.md) |

## Estado da validação

**AP3 (dezembro de 2026)**
- Modelo: validação por vaso (GroupKFold, 18 vasos simulados com clima ERA5 de Teresina), F1 0,563 da floresta
  embarcada contra 0,273 da regra fixa de índice de secagem. Detalhes e limitações em [`ia/README.md`](ia/README.md).
- Código C do modelo conferido no PC contra o scikit-learn (diferença < 10⁻⁶). Firmware com o modelo:
  RAM estática 35,9 kB (10,9 %), flash 624 kB (47,6 %).
- App: 125 suítes e 1266 testes passando, incluindo o pacote de 20 bytes, o comando `03` (com reenvio na
  próxima conexão), o aviso pelo modelo e o cliente Web Bluetooth da prévia web.
- Benchmark no nó a 80 MHz (`ensaios-ap3/ct26-benchmark.log`): 27,4 µs por inferência (969,2 µs no modelo
  antes da otimização), mesma probabilidade do Python nos 64 vetores.
- Campanha de 8,16 h em 05/12/2026 (`ensaios-ap3/`), com o notebook no lugar do app: 490 de 490 pacotes de
  20 bytes, completude de 100 %, byte 19 igual à serial nos 403 pacotes comparáveis, índice restaurado da NVS
  depois de um reinício.
- App ligado ao nó real pelo Web Bluetooth do Chromium (06/12/2026): mesma chance da serial e `03` entregue.
  No celular Android com o nó, ainda não testado.

**AP2 (24 e 25/10/2026, firmware com envio a cada 5 min e pacote de 19 bytes)**

Os testes de BLE da AP2 foram feitos com o **nRF Connect em um celular Android** e com o gravador no notebook;
o aplicativo ainda não tinha o adaptador BLE. Resumo em `ensaios/RESULTADOS.md`; números no Capítulo 7 e no
Apêndice C do relatório da AP2.
- Campanha de 24,1 h num quarto: 288 leituras, completude de 97,6 % das janelas de 5 min, 0 fora do contrato,
  0 repetidas, 0 campos ausentes, 1 lacuna (a provocada no CT-16).
- `01` respondido em 0,17 s (mediana de 10); `02` só zera o contador com a sequência do pacote em espera
  (CT-13, CT-14).
- Sol direto: 70 a 72 mil lux sem saturar (CT-02); série CSV da serial com 7 campos (CT-05).
- Queda do Bluetooth do PC: reconexão sozinha 7,2 s depois (CT-15). Gravador parado 35 min: lacuna no CSV, perda
  contada pela sequência e luz do intervalo inteira no pacote seguinte (CT-16, CT-20).
- Nó sem energia: `desconectado` em 3,6 e 5,9 s (CT-18). Reinício: id novo, sem repetidas nem perdas falsas
  (CT-17), mas a seq 1, medida 2 s depois de ligar, se perde quando o gravador demora a reconectar.

Observação: o `gravador/` aceita os dois pacotes, o de 19 bytes da AP2 e o de 20 bytes da AP3 (ver
`gravador/README.md`).
