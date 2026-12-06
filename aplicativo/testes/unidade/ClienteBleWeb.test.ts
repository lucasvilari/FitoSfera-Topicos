import { FalhaBle } from '@/infraestrutura/sensores/ClienteBle';
import { ClienteBleWeb, webBluetoothDisponivel } from '@/infraestrutura/sensores/ClienteBleWeb';
import { CONTRATO_DO_SENSOR } from '@/infraestrutura/sensores/ContratoDoSensor';

/** Um pacote de 20 bytes qualquer, com a chance de 42 % no último byte. */
const PACOTE = Uint8Array.from({ length: 20 }, (_, i) => (i === 19 ? 42 : i));

class CaracteristicaFalsa extends EventTarget {
  value?: DataView;
  escritasComResposta: number[][] = [];
  escritasSemResposta: number[][] = [];
  notificando = false;
  async readValue() {
    return new DataView(PACOTE.buffer);
  }
  async writeValueWithResponse(valor: Uint8Array) {
    this.escritasComResposta.push([...valor]);
  }
  async writeValueWithoutResponse(valor: Uint8Array) {
    this.escritasSemResposta.push([...valor]);
  }
  async startNotifications() {
    this.notificando = true;
    return this;
  }
  notificar(dados: Uint8Array) {
    this.value = new DataView(dados.buffer);
    this.dispatchEvent(new Event('characteristicvaluechanged'));
  }
}

class DispositivoFalso extends EventTarget {
  readonly leitura = new CaracteristicaFalsa();
  readonly comando = new CaracteristicaFalsa();
  conectado = false;
  falharNaDescoberta = false;
  readonly gatt = {
    get connected() {
      return dispositivo.conectado;
    },
    connect: async () => {
      this.conectado = true;
      return this.gatt;
    },
    disconnect: () => {
      this.conectado = false;
    },
    getPrimaryService: async (uuid: string) => {
      if (this.falharNaDescoberta) throw Object.assign(new Error('sem serviço'), { name: 'NotFoundError' });
      expect(uuid).toBe(CONTRATO_DO_SENSOR.servico);
      return {
        getCharacteristic: async (c: string) => (c === CONTRATO_DO_SENSOR.leitura ? this.leitura : this.comando),
      };
    },
  };
  constructor(
    readonly id: string,
    readonly name = 'FitoSfera',
  ) {
    super();
  }
}

let dispositivo: DispositivoFalso;

class BluetoothFalso extends EventTarget {
  disponivel = true;
  permitidos: DispositivoFalso[] = [];
  pedidos: unknown[] = [];
  escolha: DispositivoFalso | Error = dispositivo;
  async getAvailability() {
    return this.disponivel;
  }
  async requestDevice(opcoes: unknown) {
    this.pedidos.push(opcoes);
    if (this.escolha instanceof Error) throw this.escolha;
    return this.escolha;
  }
  async getDevices() {
    return this.permitidos;
  }
}

function montar() {
  dispositivo = new DispositivoFalso('id-do-navegador');
  const bluetooth = new BluetoothFalso();
  bluetooth.escolha = dispositivo;
  // O tipo do construtor é o da API do navegador; o falso cobre só o que o cliente usa.
  const cliente = new ClienteBleWeb(bluetooth as unknown as ConstructorParameters<typeof ClienteBleWeb>[0]);
  return { bluetooth, cliente };
}

async function escolherEConectar() {
  const montado = montar();
  const encontrado = await new Promise<string>((resolver, rejeitar) => {
    montado.cliente.procurar((d) => resolver(d.id), rejeitar);
  });
  const conexao = await montado.cliente.conectar(encontrado);
  return { ...montado, conexao };
}

test('sem Web Bluetooth no ambiente (Node, Android), o adaptador não se oferece', () => {
  expect(webBluetoothDisponivel()).toBe(false);
});

test('o estado do Bluetooth vem da disponibilidade do navegador', async () => {
  const { bluetooth, cliente } = montar();
  expect(await cliente.consultarEstado()).toBe('ligado');
  bluetooth.disponivel = false;
  expect(await cliente.consultarEstado()).toBe('desligado');
});

test('a busca abre o seletor filtrado pelo serviço do FitoSfera e devolve o escolhido', async () => {
  const { bluetooth, cliente } = montar();
  const achado = await new Promise((resolver, rejeitar) => cliente.procurar(resolver, rejeitar));
  expect(bluetooth.pedidos).toEqual([{ filters: [{ services: [CONTRATO_DO_SENSOR.servico] }] }]);
  expect(achado).toEqual({ id: 'id-do-navegador', nome: 'FitoSfera', rssi: null });
});

test('fechar o seletor sem escolher vira uma falha do Bluetooth, não um erro solto', async () => {
  const { bluetooth, cliente } = montar();
  bluetooth.escolha = Object.assign(new Error('cancelado'), { name: 'NotFoundError' });
  const falha = await new Promise<FalhaBle>((resolver) => cliente.procurar(() => undefined, resolver));
  expect(falha).toBeInstanceOf(FalhaBle);
  expect(falha.tipo).toBe('fora-de-alcance');
});

test('as notificações chegam em base64, como na biblioteca do Android, e a assinatura liga as notificações', async () => {
  const { conexao } = await escolherEConectar();
  const recebidos: (string | null)[] = [];
  conexao.monitorar((valor) => recebidos.push(valor));
  dispositivo.leitura.notificar(PACOTE);
  expect(dispositivo.leitura.notificando).toBe(true);
  expect(recebidos).toEqual([Buffer.from(PACOTE).toString('base64')]);
  expect(await conexao.ler()).toBe(Buffer.from(PACOTE).toString('base64'));
});

test('os comandos saem com os bytes do contrato: 01 e 03 com resposta, 02 NN sem resposta', async () => {
  const { conexao } = await escolherEConectar();
  await conexao.pedirLeitura();
  await conexao.avisarRega();
  await conexao.confirmarPacote(7);
  expect(dispositivo.comando.escritasComResposta).toEqual([[0x01], [0x03]]);
  expect(dispositivo.comando.escritasSemResposta).toEqual([[0x02, 7]]);
});

test('a queda do enlace avisa quem assinou, e desconectar fecha o GATT', async () => {
  const { conexao } = await escolherEConectar();
  const aviso = jest.fn();
  conexao.aoCair(aviso);
  dispositivo.dispatchEvent(new Event('gattserverdisconnected'));
  expect(aviso).toHaveBeenCalledTimes(1);
  await conexao.desconectar();
  expect(dispositivo.conectado).toBe(false);
});

test('depois de recarregar a página, o sensor já permitido volta pelo getDevices', async () => {
  const { bluetooth, cliente } = montar();
  bluetooth.permitidos = [dispositivo];
  await expect(cliente.conectar('id-do-navegador')).resolves.toBeDefined();
  await expect(cliente.conectar('outro')).rejects.toMatchObject({ tipo: 'fora-de-alcance' });
});

test('uma descoberta que falha fecha a conexão aberta, para não segurar o sensor', async () => {
  const { bluetooth, cliente } = montar();
  bluetooth.permitidos = [dispositivo];
  dispositivo.falharNaDescoberta = true;
  await expect(cliente.conectar('id-do-navegador')).rejects.toBeInstanceOf(FalhaBle);
  expect(dispositivo.conectado).toBe(false);
});
