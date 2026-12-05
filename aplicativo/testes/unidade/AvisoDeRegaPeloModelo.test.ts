import { AvaliarLeitura } from '@/aplicacao/casos-de-uso/AvaliarLeitura';
import { Leitura } from '@/dominio/modelos/Leitura';
import { FontesDeJardim } from '@/dominio/portas/FontesDeJardim';
import { LIMIAR_DO_AVISO_DE_REGA, precisaDeAguaPeloModelo } from '@/dominio/regras/RegaPeloModelo';
import {
  NotificadorFalso,
  plantaDeTeste,
  RelogioParado,
  RepositorioDeAvisosEmMemoria,
  RepositorioDePlantasEmMemoria,
  SensorFixo,
} from '../apoio/fakes';

const agora = new Date(2026, 9, 22, 14);
// Dentro de todas as faixas de teste: o único aviso possível é o do modelo.
const leituraNormal: Leitura = { umidadePercentual: 60, temperaturaCelsius: 24, luminosidadeLux: 9000, medidaEm: agora };

function montar() {
  let leitura: Leitura = leituraNormal;
  const fontes: FontesDeJardim = { obter: async () => new SensorFixo(leitura) };
  const notificador = new NotificadorFalso(true);
  const avisos = new RepositorioDeAvisosEmMemoria();
  const plantas = new RepositorioDePlantasEmMemoria([plantaDeTeste({ id: 'p1', apelido: 'Manjericão' })]);
  const uso = new AvaliarLeitura(plantas, new SensorFixo(leitura), notificador, avisos, new RelogioParado(agora), fontes);
  return {
    notificador,
    avaliar: (probabilidadeDeRega?: number) => {
      leitura = probabilidadeDeRega === undefined ? leituraNormal : { ...leituraNormal, probabilidadeDeRega };
      return uso.executar();
    },
  };
}

test('a regra compara a chance com o limiar do firmware e não opina sem ela', () => {
  expect(precisaDeAguaPeloModelo(leituraNormal)).toBeNull();
  expect(precisaDeAguaPeloModelo({ ...leituraNormal, probabilidadeDeRega: LIMIAR_DO_AVISO_DE_REGA })).toBe(true);
  expect(precisaDeAguaPeloModelo({ ...leituraNormal, probabilidadeDeRega: 0.1 })).toBe(false);
});

test('avisa uma vez quando a chance passa do limiar, com a porcentagem no corpo', async () => {
  const { avaliar, notificador } = montar();
  expect(await avaliar(0.2)).toEqual([]);

  const entregues = await avaliar(0.47);
  expect(entregues).toHaveLength(1);
  expect(entregues[0]).toMatchObject({ idPlanta: 'p1', titulo: 'Manjericão provavelmente precisa de água' });
  expect(entregues[0].corpo).toContain('47%');

  expect(await avaliar(0.6)).toEqual([]);
  expect(notificador.entregues).toHaveLength(1);
});

test('depois da rega registrada (chance zerada no sensor), o próximo ciclo avisa de novo', async () => {
  const { avaliar, notificador } = montar();
  await avaliar(0.5);
  await avaliar(0);
  await avaliar(0.4);
  expect(notificador.entregues).toHaveLength(2);
});

test('pacote sem a chance não esquece o aviso já dado', async () => {
  const { avaliar, notificador } = montar();
  await avaliar(0.5);
  await avaliar(undefined);
  await avaliar(0.5);
  expect(notificador.entregues).toHaveLength(1);
});
