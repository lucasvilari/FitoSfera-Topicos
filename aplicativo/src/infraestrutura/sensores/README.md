# Sensores do ambiente

O domínio pede leituras pela porta [`SensorDeAmbiente`](../../dominio/portas/SensorDeAmbiente.ts), que tem quatro
operações:

| Operação | O que faz |
| --- | --- |
| `lerLeituraAtual()` | Devolve na hora a leitura mais recente (`Leitura`), ou `null` quando ainda não há nenhuma. |
| `aguardarLeitura()` | Devolve a leitura guardada se for recente; senão, liga ao sensor se preciso e espera a próxima, até o tempo limite. `null` quando nada chega. Usada pela verificação de avisos. |
| `observarLeituras(aoReceber)` | Avisa cada leitura nova; devolve uma função que encerra a observação. |
| `consultarEstadoDaConexao()` | Devolve o `EstadoDaConexao`: `indisponivel`, `sem-permissao`, `desconectado`, `conectando` ou `conectado`. |
| `observarConexao(aoMudar)` | Avisa na hora e a cada mudança a `ConexaoDoSensor`: o estado e a hora da última comunicação (a chegada da última leitura). |

O indicador de conexão do detalhe da planta e da tela de pareamento usa `observarConexao`, então muda assim que
o estado muda, sem ficar consultando. Com o sensor Bluetooth, `sem-permissao` aparece quando as permissões de
Bluetooth foram negadas; ao permitir na tela de pareamento, o app reconecta na hora.

Uma `Leitura` tem umidade do ar (%), temperatura (°C), luminosidade (lux) e o momento da medição (`medidaEm`).
A luminosidade é `null` quando o sensor de luz não respondeu mas os outros dois sim: nesse caso a planta fica
"sem dados" (nunca "ok") e a luz não gera aviso de desvio.

## Implementações

| Valor de `EXPO_PUBLIC_SENSOR` | Implementação | Comportamento |
| --- | --- | --- |
| vazio | Depende do ambiente | Em desenvolvimento usa o simulado; em produção usa o Bluetooth. |
| `bluetooth` | [`CentralDeSensoresBluetooth`](CentralDeSensoresBluetooth.ts) | O sensor físico do [firmware](../../../../firmware/README.md), por BLE. Na web, usa o Web Bluetooth do navegador quando ele existe (Chromium); sem ele e sem o módulo nativo (Expo Go), vira o indisponível. |
| `indisponivel` ou qualquer outro valor | [`SensorIndisponivel`](SensorIndisponivel.ts) | Nunca tem leitura; as plantas aparecem como "sem dados". |
| `simulado` | [`SensorSimulado`](SensorSimulado.ts) | Para desenvolvimento. Gera leituras de um ambiente de casa que variam ao longo do dia, a cada 5 segundos. |

Para rodar com o sensor simulado:

```bash
EXPO_PUBLIC_SENSOR=simulado npm run web
```

O valor também pode ir num arquivo `.env` na raiz do projeto. Em desenvolvimento, o simulador já é o padrão;
use `EXPO_PUBLIC_SENSOR=indisponivel` para desativá-lo. Depois de mudar o valor, reinicie o Expo com `--clear`
para o app ser montado de novo.
Cada jardim precisa associar um sensor antes de exibir leituras; no desenvolvimento é possível associar seu próprio
sensor simulado pela tela do jardim. Cenários e desconexão do simulador são independentes por jardim. Jardins sem
sensor mostram "sem dados".

Quando o simulador está ativo, a aba **Ajustes** permite escolher independentemente para o jardim selecionado níveis
automáticos, baixos ou altos de umidade, temperatura e luminosidade. As condições podem ser combinadas livremente; há também um
atalho para clima quente, seco e ensolarado e uma opção de desconexão. Esses controles nunca aparecem na
configuração padrão de produção.

**Luz acumulada no simulador:** como o sensor físico, o simulado manda em cada leitura um contador de luz
(lux × minutos), e o app soma a luz do dia pelo mesmo caminho. O simulador se comporta como um aparelho sempre ligado:
o id de reinício é fixo, e o contador é a luz da curva automática somada desde 1º de janeiro de 2026, calculada pela
hora. Por isso reabrir o app dá o mesmo contador, sem marcar o dia como incompleto, e um trecho sem medição conta a
luz da curva. Com a luz forçada em baixa ou alta, o contador soma o nível forçado entre medições de até 15 minutos de
distância, também desconectado; essa diferença vale só até o app fechar.

Para ter um dia inteiro de luz na hora, o botão **Simular sol desde as 7h** (aba Ajustes, com o simulador em uso no
jardim) grava períodos de 5 minutos com sol forte de 40.000 lux (`LUX_DO_SOL_FORTE`) das 7h até agora, e o contador
do simulador continua somando dali.

**Modo de demonstração com o sensor físico:** serve para apresentar o app quando o sensor só foi ligado na hora da
apresentação, depois das 7h. Vinte toques seguidos no botão **Ajustes** da barra de abas, com no máximo 1,5 s entre
um e outro, mostram o cartão "Modo de demonstração" no fim dos Ajustes. Nada avisa a contagem. O modo fica só na
memória: fechar o app desliga, e "Desligar o modo" também.

O botão **Simular sol desde as 7h** do cartão
([`SimularSolNaDemonstracao`](../../aplicacao/casos-de-uso/SimularSolNaDemonstracao.ts)) forja sol de 40.000 lux das 7h
até o ponto em que a luz medida pelo sensor começa hoje, e mantém essa luz medida. A regra está em
[`LuzDeDemonstracao.ts`](../../dominio/regras/LuzDeDemonstracao.ts):

- A luz medida é a sequência de períodos completos e encadeados que termina na marca do contador. Ela para no
  reinício do sensor, num buraco ou às 7h.
- A marca não muda, então o próximo pacote do sensor continua a conta normalmente.
- Os períodos incompletos de hoje, como o do reinício ao ligar o sensor, saem, para o cartão "Luz de hoje" não marcar
  o dia como incompleto.
- Sem nenhuma leitura do sensor hoje, ou antes das 7h, nada é gravado. Apertar de novo não forja duas vezes.

O cartão só existe no app com o sensor Bluetooth (`EXPO_PUBLIC_SENSOR=bluetooth` ou o build de produção). O botão
fica desligado quando o jardim selecionado não tem um sensor físico associado.

## Sensor físico por Bluetooth

**Biblioteca:** [`react-native-ble-plx`](https://github.com/dotintent/react-native-ble-plx). É a biblioteca BLE
mais usada com Expo, tem plugin de configuração próprio (declarado em `app.config.ts`) e cobre tudo o que o
contrato do firmware pede: busca filtrada por serviço, conexão, leitura, notificação e escrita. Como depende de
código nativo, **não roda no Expo Go**: é preciso um development build (`npx expo run:android`). No Expo Go e na
web o app continua abrindo, com o sensor indisponível.

**Como as peças se dividem:**

| Arquivo | Papel |
| --- | --- |
| [`ContratoDoSensor.ts`](ContratoDoSensor.ts) | UUIDs, comando de leitura e tempo limite, copiados do README do firmware. |
| [`DecodificadorDoPacote.ts`](DecodificadorDoPacote.ts) | Pacotes legado (8 bytes), da AP2 (19 bytes) e atual (20 bytes, com a chance de precisar de água), em base64 → medições e metadados. Testado contra exemplos do firmware. |
| [`ClienteBle.ts`](ClienteBle.ts) | O pedaço da biblioteca de que o sensor precisa. |
| [`ClienteBlePlx.ts`](ClienteBlePlx.ts) | A implementação com a `react-native-ble-plx` e o pedido de permissões. É o único arquivo que importa a biblioteca, e só é carregado quando o módulo nativo existe. |
| [`ClienteBleWeb.ts`](ClienteBleWeb.ts) | A implementação com o Web Bluetooth do navegador, para a prévia web falar com o sensor de verdade num computador (`EXPO_PUBLIC_SENSOR=bluetooth npm run web`, no Chromium; no Linux, com `--enable-experimental-web-platform-features`). A busca abre o seletor de dispositivos do navegador. |
| [`SensorBluetooth.ts`](SensorBluetooth.ts) | Implementa `SensorDeAmbiente` e `PareamentoDoSensor` (em `aplicacao/portas/`): conexão, reconexão e pareamento. |
| [`CentralDeSensoresBluetooth.ts`](CentralDeSensoresBluetooth.ts) | Mantém os dispositivos pareados separados e escolhe uma conexão por ID. |
| [`FontesDosJardins.ts`](FontesDosJardins.ts) | Resolve o sensor associado ao jardim; sem associação, usa o indisponível. |

**Pareamento:** na aba **Ajustes**, "Parear sensor" abre a tela que pede as permissões (Bluetooth no Android 12+,
localização no 11 ou antes), procura por 15 s os sensores que anunciam o serviço do FitoSfera e lista do sinal
mais forte para o mais fraco. Todos se chamam `FitoSfera`, então a lista mostra o final do endereço. Tocar num
sensor conecta e espera a primeira leitura (até 20 s); só então é incluído em
`fitosfera:v2:sensores-pareados`. Parear não associa automaticamente o dispositivo ao jardim: a escolha é feita
na tela do jardim. O registro antigo `fitosfera:v2:sensor-pareado` continua legível após atualizar o app.

**Protocolo e atualização:** o firmware publica automaticamente a cada minuto, o que deixa a soma da luz do dia mais fiel. O pacote atual tem 20 bytes, com
sequência, id do reinício, acumulado de luz desde o boot, tempo sem confirmação, as três medições e a chance de o
vaso precisar de água, calculada pelo modelo que roda no sensor (`probabilidadeDeRega` na `Leitura`, ausente quando
o byte vem `0xFF`); o app envia `[0x02, sequência]` depois de processar cada pacote válido. Ao registrar uma rega
de agora, `RegistrarRega` chama `informarRega()` do sensor do jardim, que escreve `[0x03]` e zera o índice de
secagem no nó; sem conexão, o aviso fica guardado e vai na próxima. `AvaliarLeitura` avisa "provavelmente precisa
de água" quando a chance passa de `LIMIAR_DO_AVISO_DE_REGA` (o mesmo limiar do firmware), uma vez por ciclo. Pacote sem temperatura ou umidade é confirmado, mas
não vira uma leitura parcial no painel; luminosidade ausente vira `null`. O decodificador também mantém compatibilidade
com o pacote legado de 8 bytes. O acumulado do firmware não é o acumulado diário da planta: o total do dia é calculado a partir dos períodos de luz recebida (veja abaixo).

**Luz recebida sem conexão:** a `Leitura` do pacote atual traz o `contadorDeLuz`: acumulado, id do reinício, segundos
sem confirmação e, calculada a partir deles, a data e a hora da última comunicação. A cada leitura, o `SensorComCache`
passa o contador ao `RegistroDeLuzRecebida`, que compara com o último valor salvo do jardim e guarda a diferença. O
primeiro contador recebido e um reinício do sensor não contam luz, porque o valor não diz nada sobre o período, e o
reinício deixa um período marcado como incompleto. Um pacote repetido não soma nada, e um pacote atrasado, com contador
menor, é ignorado. O pacote de 8 bytes não tem contador e não gera luz recebida.

**Luz do dia:** a regra [`LuzDoDia`](../../dominio/regras/LuzDoDia.ts) soma os períodos que caem no dia, da meia-noite
local até agora, e converte lux × minutos em DLI (mol/m²), a unidade da meta `luzDiaria` do catálogo. A conversão usa
o fator da luz do sol (1 lux ≈ 0,0185 µmol/m²/s), então é uma aproximação que erra mais com LED ou lâmpada.

- Um período que atravessa a meia-noite é dividido entre os dois dias na proporção do tempo. Se ele cobrir mais de
  3 horas entre as 6h e as 18h, não dá para saber em que dia a luz caiu, e o dia fica incompleto.
- O dia também fica incompleto com um reinício do sensor ou sem contato com ele há mais de 20 min. Dia incompleto
  não deve ser lido como falta de luz.
- O progresso é a luz do dia dividida pelo mínimo da meta. A projeção estima o dia inteiro supondo que a luz segue a
  curva de um dia de sol, das 6h às 18h. Antes de cerca de 8h30 ela não é feita, porque seria quase um chute.
- O caso de uso `ObterLuzDoDia` junta a luz do jardim da planta com a meta dela (ou a da espécie no catálogo) e
  alimenta o cartão "Luz de hoje" do detalhe da planta. O cartão é buscado de novo a cada minuto, para o sensor
  calado virar "dados incompletos" sem sair da tela, e a cada leitura; por isso o
  `SensorComCache` só entrega uma leitura observada depois de contabilizar a luz dela. Com o dia incompleto, o cartão
  mostra um aviso no lugar da porcentagem, a menos que a meta já tenha sido alcançada.

**Reconexão:** quando o app abre, a primeira leitura pedida pelo jardim conecta ao sensor associado. Se a ligação
cair ou o sensor estiver fora de alcance, o app tenta de novo sozinho, com espera crescente
(`esperaParaReconectar`): 5 s, 10 s, 20 s, 40 s e, dali em diante, a cada 60 s. A espera volta ao começo assim que
uma conexão dá certo. Com o Bluetooth do celular desligado, o app não gasta tentativas: espera a pessoa ligar e
reconecta na hora. A hora da leitura é a da chegada do pacote, porque o firmware não tem relógio.

## Falhas e mensagens

Os erros da `react-native-ble-plx` são traduzidos em [`ClassificadorDeErroBle.ts`](ClassificadorDeErroBle.ts) para
um `FalhaBle`, sem o vocabulário da biblioteca. O `SensorBluetooth` transforma esse tipo no motivo que a interface
mostra: na tela de pareamento, um `MotivoDaFalhaDoPareamento`; durante o uso, o `problema` da `ConexaoDoSensor`,
que o indicador de conexão exibe junto do horário da próxima tentativa. Os textos ficam em
[`src/textos/index.ts`](../../textos/index.ts) (grupos `pareamento.falhas` e `conexao.problemas`), cada um com o
que aconteceu e o que fazer.

| Situação | Código da biblioteca | Ao parear | Durante o uso |
| --- | --- | --- | --- |
| Bluetooth desligado | `BluetoothPoweredOff` (102), ou o estado `PoweredOff` antes de tentar | `bluetooth-desligado`, com atalho para as configurações do Bluetooth | `bluetooth-desligado`; reconecta ao ligar |
| Permissão negada | `BluetoothUnauthorized` (101), `LocationServicesDisabled` (601) | `permissao-negada`, com atalho para as configurações do app | estado `sem-permissao` |
| Fora de alcance | `DeviceConnectionFailed`, `DeviceDisconnected`, `DeviceNotFound`, `DeviceNotConnected` (200–205) | `fora-de-alcance` | `fora-de-alcance`; tenta de novo com espera crescente |
| Tempo esgotado | `OperationTimedOut` (3) | `tempo-esgotado` | `tempo-esgotado`; tenta de novo |
| Falha de leitura | descoberta, leitura, escrita ou notificação (300, 400–403) | `falha-na-leitura` | `falha-na-leitura`; tenta de novo |
| Conectou, mas nenhum pacote em 20 s | — | `sem-leitura` | — |
| Qualquer outro erro | — | `falha-na-conexao` | `fora-de-alcance` |

O firmware aceita **um celular por vez** e, enquanto houver um conectado, para de anunciar. Por isso a mensagem de
"fora de alcance" também lembra de conferir se outro celular não está ocupando o sensor.

Para testar com o sensor no desenvolvimento:

```bash
EXPO_PUBLIC_SENSOR=bluetooth npx expo run:android
```

## Como acrescentar um sensor

1. Crie nesta pasta uma classe que implemente `SensorDeAmbiente`, como o `SensorBluetooth`.
2. Acrescente o valor correspondente em [`escolherSensor.ts`](../../composicao/escolherSensor.ts).
3. Cubra a classe e a escolha em `testes/unidade/sensores.test.ts`.

Nada em `aplicacao/` ou `apresentacao/` muda. O teste `testes/unidade/arquitetura.test.ts` garante que o domínio
não importa Expo, React Native, BLE ou AsyncStorage, e que aplicação e apresentação não importam a
infraestrutura.
