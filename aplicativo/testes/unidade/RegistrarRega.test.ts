import { RegistrarRega } from '@/aplicacao/casos-de-uso/RegistrarRega';
import { RepositorioDeRegasAsyncStorage } from '@/infraestrutura/persistencia/RepositorioDeRegasAsyncStorage';
import { ArmazenamentoEmMemoria } from '../apoio/ArmazenamentoEmMemoria';
import { FontesDeJardim } from '@/dominio/portas/FontesDeJardim';
import {
  plantaDeTeste,
  RelogioParado,
  RepositorioDePlantasEmMemoria,
  RepositorioDeRegasEmMemoria,
  SensorFixo,
} from '../apoio/fakes';

const agora = new Date('2026-10-18T18:30:00.000Z');
const gerador = { gerar: () => 'r1' };

test('registra a planta, o identificador e o horário atual', async () => {
  const regas = new RepositorioDeRegasEmMemoria();
  const casoDeUso = new RegistrarRega(regas, gerador, new RelogioParado(agora));

  const registrada = await casoDeUso.executar('p1');

  expect(registrada).toEqual({ id: 'r1', idPlanta: 'p1', regadaEm: agora });
  expect(regas.salvas).toEqual([registrada]);
});

test('a rega continua disponível depois de reabrir o repositório', async () => {
  const armazenamento = new ArmazenamentoEmMemoria();
  const regas = new RepositorioDeRegasAsyncStorage(armazenamento);
  await new RegistrarRega(regas, gerador, new RelogioParado(agora)).executar('p1');

  const reaberto = new RepositorioDeRegasAsyncStorage(armazenamento);
  expect(await reaberto.listarPorPlanta('p1')).toEqual([{ id: 'r1', idPlanta: 'p1', regadaEm: agora }]);
});

describe('rega de outro dia', () => {
  const agoraLocal = new Date(2026, 10, 17, 18, 30);
  const casoDeUso = (regas = new RepositorioDeRegasEmMemoria()) =>
    new RegistrarRega(regas, gerador, new RelogioParado(agoraLocal));

  test('um dia passado vira o meio-dia daquele dia', async () => {
    const registrada = await casoDeUso().executar('p1', { dia: 15, mes: 11, ano: 2026 });
    expect(registrada.regadaEm).toEqual(new Date(2026, 10, 15, 12));
  });

  test('hoje vale como agora', async () => {
    const registrada = await casoDeUso().executar('p1', { dia: 17, mes: 11, ano: 2026 });
    expect(registrada.regadaEm).toEqual(agoraLocal);
  });

  test('recusa dia no futuro e dia que não existe, sem gravar nada', async () => {
    const regas = new RepositorioDeRegasEmMemoria();
    await expect(casoDeUso(regas).executar('p1', { dia: 18, mes: 11, ano: 2026 })).rejects.toMatchObject({
      motivo: 'data-no-futuro',
    });
    await expect(casoDeUso(regas).executar('p1', { dia: 31, mes: 2, ano: 2026 })).rejects.toMatchObject({
      motivo: 'data-invalida',
    });
    await expect(casoDeUso(regas).executar('p1', 'ilegivel')).rejects.toMatchObject({ motivo: 'data-invalida' });
    expect(regas.salvas).toEqual([]);
  });
});

describe('aviso ao sensor do jardim (modelo de rega)', () => {
  const agoraLocal = new Date(2026, 10, 17, 18, 30);

  function montar(opcoes: { falhar?: boolean } = {}) {
    const sensor = new SensorFixo(null);
    const informarRega = jest.fn(async () => {
      if (opcoes.falhar) throw new Error('sensor fora do ar');
    });
    Object.assign(sensor, { informarRega });
    const jardinsPedidos: string[] = [];
    const fontes: FontesDeJardim = {
      obter: async (idJardim) => {
        jardinsPedidos.push(idJardim);
        return sensor;
      },
    };
    const plantas = new RepositorioDePlantasEmMemoria([plantaDeTeste({ id: 'p1', idJardim: 'varanda' })]);
    const regas = new RepositorioDeRegasEmMemoria();
    const casoDeUso = new RegistrarRega(regas, gerador, new RelogioParado(agoraLocal), { plantas, fontes });
    return { casoDeUso, informarRega, jardinsPedidos, regas };
  }

  test('a rega de agora zera o índice do sensor do jardim da planta', async () => {
    const { casoDeUso, informarRega, jardinsPedidos } = montar();
    await casoDeUso.executar('p1');
    expect(jardinsPedidos).toEqual(['varanda']);
    expect(informarRega).toHaveBeenCalledTimes(1);
  });

  test('a rega de hoje pelo campo da data também avisa', async () => {
    const { casoDeUso, informarRega } = montar();
    await casoDeUso.executar('p1', { dia: 17, mes: 11, ano: 2026 });
    expect(informarRega).toHaveBeenCalledTimes(1);
  });

  test('a rega de um dia passado não mexe no sensor', async () => {
    const { casoDeUso, informarRega } = montar();
    await casoDeUso.executar('p1', { dia: 15, mes: 11, ano: 2026 });
    expect(informarRega).not.toHaveBeenCalled();
  });

  test('se o sensor falhar, a rega continua registrada', async () => {
    const { casoDeUso, regas } = montar({ falhar: true });
    const aviso = jest.spyOn(console, 'warn').mockImplementation(() => undefined);
    await expect(casoDeUso.executar('p1')).resolves.toMatchObject({ idPlanta: 'p1' });
    expect(regas.salvas).toHaveLength(1);
    aviso.mockRestore();
  });
});
