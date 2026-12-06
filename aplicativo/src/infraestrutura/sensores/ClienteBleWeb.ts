import { ClienteBle, ConexaoBle, DispositivoBle, EstadoDoBluetooth, FalhaBle, TipoDaFalhaBle } from './ClienteBle';
import { CONTRATO_DO_SENSOR } from './ContratoDoSensor';

/**
 * O cliente BLE da prévia web, pelo Web Bluetooth do navegador (Chromium). Existe para testar o app inteiro com o
 * sensor de verdade num computador: o resto do caminho (SensorBluetooth, decodificador, confirmação, comando 03,
 * aviso e telas) é o mesmo do Android. Só esta camada troca a `react-native-ble-plx` pela API do navegador.
 *
 * Diferenças do Android, impostas pelo navegador: a busca abre o seletor de dispositivos do próprio navegador (e
 * precisa de um toque da pessoa), e cada dispositivo escolhido só pode ser reaberto pelo id que o navegador deu.
 */

// Tipos mínimos do Web Bluetooth: a API não faz parte do DOM padrão do TypeScript.
interface CaracteristicaWeb extends EventTarget {
  readonly value?: DataView;
  readValue(): Promise<DataView>;
  writeValueWithResponse(valor: Uint8Array): Promise<void>;
  writeValueWithoutResponse(valor: Uint8Array): Promise<void>;
  startNotifications(): Promise<CaracteristicaWeb>;
}
interface ServicoWeb {
  getCharacteristic(uuid: string): Promise<CaracteristicaWeb>;
}
interface ServidorGattWeb {
  readonly connected: boolean;
  connect(): Promise<ServidorGattWeb>;
  disconnect(): void;
  getPrimaryService(uuid: string): Promise<ServicoWeb>;
}
interface DispositivoWeb extends EventTarget {
  readonly id: string;
  readonly name?: string;
  readonly gatt?: ServidorGattWeb;
}
interface BluetoothWeb extends EventTarget {
  getAvailability(): Promise<boolean>;
  requestDevice(opcoes: { filters: { services: string[] }[] }): Promise<DispositivoWeb>;
  getDevices?(): Promise<DispositivoWeb[]>;
}

const { servico, leitura, comando } = CONTRATO_DO_SENSOR;
const TEMPO_LIMITE_DA_CONEXAO_MS = 15_000;

function bluetoothDoNavegador(): BluetoothWeb | null {
  const navegador = (globalThis as { navigator?: { bluetooth?: BluetoothWeb } }).navigator;
  return navegador?.bluetooth ?? null;
}

/** O navegador tem Web Bluetooth (Chromium; no Linux, com os recursos experimentais da plataforma ligados). */
export function webBluetoothDisponivel(): boolean {
  return bluetoothDoNavegador() !== null;
}

function paraBase64(dados: DataView): string {
  let binario = '';
  for (let i = 0; i < dados.byteLength; i++) binario += String.fromCharCode(dados.getUint8(i));
  return btoa(binario);
}

function deBase64(valor: string): Uint8Array {
  const binario = atob(valor);
  return Uint8Array.from(binario, (letra) => letra.charCodeAt(0));
}

/** Os erros do Web Bluetooth são DOMException; o nome diz o motivo. */
function classificar(erro: unknown): FalhaBle {
  if (erro instanceof FalhaBle) return erro;
  const nome = (erro as { name?: string } | null)?.name;
  const tipo: TipoDaFalhaBle =
    nome === 'NotFoundError' || nome === 'NetworkError'
      ? 'fora-de-alcance'
      : nome === 'SecurityError' || nome === 'NotAllowedError'
        ? 'sem-permissao'
        : nome === 'TimeoutError'
          ? 'tempo-esgotado'
          : nome === 'NotSupportedError' || nome === 'InvalidStateError'
            ? 'falha-na-leitura'
            : 'desconhecido';
  return new FalhaBle(tipo, erro);
}

function comTempoLimite<T>(promessa: Promise<T>, ms: number): Promise<T> {
  return new Promise((resolver, rejeitar) => {
    const temporizador = setTimeout(() => rejeitar(new FalhaBle('tempo-esgotado')), ms);
    promessa.then(
      (valor) => {
        clearTimeout(temporizador);
        resolver(valor);
      },
      (erro: unknown) => {
        clearTimeout(temporizador);
        rejeitar(erro);
      },
    );
  });
}

export class ClienteBleWeb implements ClienteBle {
  /** Os dispositivos que a pessoa já escolheu no seletor, pelo id do navegador. */
  private readonly conhecidos = new Map<string, DispositivoWeb>();

  constructor(private readonly bluetooth: BluetoothWeb = bluetoothDoNavegador() as BluetoothWeb) {}

  async pedirPermissoes(): Promise<boolean> {
    return true;
  }

  async temPermissoes(): Promise<boolean> {
    return true;
  }

  async consultarEstado(): Promise<EstadoDoBluetooth> {
    try {
      return (await this.bluetooth.getAvailability()) ? 'ligado' : 'desligado';
    } catch {
      return 'desconhecido';
    }
  }

  observarEstado(aoMudar: (estado: EstadoDoBluetooth) => void): () => void {
    const ouvinte = (evento: Event) => aoMudar((evento as Event & { value?: boolean }).value ? 'ligado' : 'desligado');
    this.bluetooth.addEventListener('availabilitychanged', ouvinte);
    return () => this.bluetooth.removeEventListener('availabilitychanged', ouvinte);
  }

  /** Abre o seletor do navegador, filtrado pelo serviço do FitoSfera; a escolha da pessoa vira o "encontrado". */
  procurar(aoEncontrar: (dispositivo: DispositivoBle) => void, aoFalhar: (erro: FalhaBle) => void): () => void {
    let cancelada = false;
    this.bluetooth
      .requestDevice({ filters: [{ services: [servico] }] })
      .then((dispositivo) => {
        this.conhecidos.set(dispositivo.id, dispositivo);
        if (!cancelada) aoEncontrar({ id: dispositivo.id, nome: dispositivo.name ?? null, rssi: null });
      })
      .catch((erro: unknown) => {
        if (!cancelada) aoFalhar(classificar(erro));
      });
    return () => {
      cancelada = true;
    };
  }

  /** Depois de recarregar a página, o navegador ainda devolve os dispositivos já permitidos por `getDevices`. */
  private async dispositivo(id: string): Promise<DispositivoWeb> {
    const conhecido = this.conhecidos.get(id);
    if (conhecido) return conhecido;
    const permitidos = (await this.bluetooth.getDevices?.()) ?? [];
    const achado = permitidos.find((dispositivo) => dispositivo.id === id);
    if (!achado) throw new FalhaBle('fora-de-alcance');
    this.conhecidos.set(id, achado);
    return achado;
  }

  async conectar(id: string): Promise<ConexaoBle> {
    const dispositivo = await this.dispositivo(id);
    const gatt = dispositivo.gatt;
    if (!gatt) throw new FalhaBle('desconhecido');
    let caracteristicaDeLeitura: CaracteristicaWeb;
    let caracteristicaDeComando: CaracteristicaWeb;
    try {
      await comTempoLimite(gatt.connect(), TEMPO_LIMITE_DA_CONEXAO_MS);
      const servicoDoSensor = await gatt.getPrimaryService(servico);
      caracteristicaDeLeitura = await servicoDoSensor.getCharacteristic(leitura);
      caracteristicaDeComando = await servicoDoSensor.getCharacteristic(comando);
    } catch (erro) {
      // Como no Android: uma conexão que abriu e falhou na descoberta fica pendurada e segura o sensor.
      if (gatt.connected) gatt.disconnect();
      throw classificar(erro);
    }

    return {
      monitorar(aoReceber) {
        const ouvinte = (evento: Event) => {
          const valor = (evento.target as CaracteristicaWeb).value;
          aoReceber(valor ? paraBase64(valor) : null);
        };
        caracteristicaDeLeitura.addEventListener('characteristicvaluechanged', ouvinte);
        // A assinatura é o que faz o nó medir e enviar na hora (firmware), então ela sai já aqui.
        void caracteristicaDeLeitura.startNotifications().catch(() => undefined);
        return () => caracteristicaDeLeitura.removeEventListener('characteristicvaluechanged', ouvinte);
      },
      async ler() {
        try {
          return paraBase64(await caracteristicaDeLeitura.readValue());
        } catch (erro) {
          throw classificar(erro);
        }
      },
      async pedirLeitura() {
        try {
          await caracteristicaDeComando.writeValueWithResponse(deBase64(CONTRATO_DO_SENSOR.pedidoDeLeitura));
        } catch (erro) {
          throw classificar(erro);
        }
      },
      async confirmarPacote(sequencia) {
        try {
          await caracteristicaDeComando.writeValueWithoutResponse(
            Uint8Array.of(CONTRATO_DO_SENSOR.comandoDeConfirmacao, sequencia),
          );
        } catch (erro) {
          throw classificar(erro);
        }
      },
      async avisarRega() {
        // Com resposta, como no Android: se falhar, o sensor tenta de novo na próxima conexão.
        try {
          await caracteristicaDeComando.writeValueWithResponse(deBase64(CONTRATO_DO_SENSOR.avisoDeRega));
        } catch (erro) {
          throw classificar(erro);
        }
      },
      aoCair(aviso) {
        const ouvinte = () => aviso();
        dispositivo.addEventListener('gattserverdisconnected', ouvinte);
        return () => dispositivo.removeEventListener('gattserverdisconnected', ouvinte);
      },
      async desconectar() {
        if (gatt.connected) gatt.disconnect();
      },
    };
  }
}
