import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import { AcompanharConexaoDoSensor } from '@/aplicacao/casos-de-uso/AcompanharConexaoDoSensor';
import { AjustarPreferencias } from '@/aplicacao/casos-de-uso/AjustarPreferencias';
import { AtualizarLeituras } from '@/aplicacao/casos-de-uso/AtualizarLeituras';
import { AvaliarLeitura } from '@/aplicacao/casos-de-uso/AvaliarLeitura';
import { CadastrarPlanta } from '@/aplicacao/casos-de-uso/CadastrarPlanta';
import { CompararRendimento } from '@/aplicacao/casos-de-uso/CompararRendimento';
import { EditarPlanta } from '@/aplicacao/casos-de-uso/EditarPlanta';
import { ExcluirJardim } from '@/aplicacao/casos-de-uso/ExcluirJardim';
import { ExcluirPlanta } from '@/aplicacao/casos-de-uso/ExcluirPlanta';
import { ListarJardimVirtual } from '@/aplicacao/casos-de-uso/ListarJardimVirtual';
import { ListarRegasDaPlanta } from '@/aplicacao/casos-de-uso/ListarRegasDaPlanta';
import { ObterPlantaDoJardim } from '@/aplicacao/casos-de-uso/ObterPlantaDoJardim';
import { ObterColheitasDaPlanta } from '@/aplicacao/casos-de-uso/ObterColheitasDaPlanta';
import { ObterHistoricoDaPlanta } from '@/aplicacao/casos-de-uso/ObterHistoricoDaPlanta';
import { ObterLeituraAtual } from '@/aplicacao/casos-de-uso/ObterLeituraAtual';
import { ObterLuzDoDia } from '@/aplicacao/casos-de-uso/ObterLuzDoDia';
import { PesquisarEspecies } from '@/aplicacao/casos-de-uso/PesquisarEspecies';
import { RegistrarColheita } from '@/aplicacao/casos-de-uso/RegistrarColheita';
import { RegistrarRega } from '@/aplicacao/casos-de-uso/RegistrarRega';
import { SimularSolNaDemonstracao } from '@/aplicacao/casos-de-uso/SimularSolNaDemonstracao';
import { ApagarRegistros } from '@/aplicacao/casos-de-uso/ApagarRegistros';
import { GerenciarJardins } from '@/aplicacao/casos-de-uso/GerenciarJardins';
import { RepositorioDeEspeciesLocal } from '@/infraestrutura/catalogo/RepositorioDeEspeciesLocal';
import { GeradorDeIdentificadorAleatorio } from '@/infraestrutura/identificador/GeradorDeIdentificadorAleatorio';
import { ArmazenamentoComMigracao } from '@/infraestrutura/persistencia/ArmazenamentoComMigracao';
import { MigradorDoArmazenamento } from '@/infraestrutura/persistencia/MigradorDoArmazenamento';
import { RegistroDeDesviosEmAbertoAsyncStorage } from '@/infraestrutura/persistencia/RegistroDeDesviosEmAbertoAsyncStorage';
import { RepositorioDeAvisosAsyncStorage } from '@/infraestrutura/persistencia/RepositorioDeAvisosAsyncStorage';
import { RepositorioDeColheitasAsyncStorage } from '@/infraestrutura/persistencia/RepositorioDeColheitasAsyncStorage';
import { RepositorioDePlantasAsyncStorage } from '@/infraestrutura/persistencia/RepositorioDePlantasAsyncStorage';
import { RepositorioDePreferenciasAsyncStorage } from '@/infraestrutura/persistencia/RepositorioDePreferenciasAsyncStorage';
import { RepositorioDeRegasAsyncStorage } from '@/infraestrutura/persistencia/RepositorioDeRegasAsyncStorage';
import { CacheDeLeiturasAsyncStorage } from '@/infraestrutura/persistencia/CacheDeLeiturasAsyncStorage';
import { RegistroDeExclusoesPendentesAsyncStorage } from '@/infraestrutura/persistencia/RegistroDeExclusoesPendentesAsyncStorage';
import { RegistroDeLuzRecebidaAsyncStorage } from '@/infraestrutura/persistencia/RegistroDeLuzRecebidaAsyncStorage';
import { RepositorioDeJardinsAsyncStorage } from '@/infraestrutura/persistencia/RepositorioDeJardinsAsyncStorage';
import { CentralDeSensoresBluetooth } from '@/infraestrutura/sensores/CentralDeSensoresBluetooth';
import { FontesDosJardins } from '@/infraestrutura/sensores/FontesDosJardins';
import { SensorSimulado } from '@/infraestrutura/sensores/SensorSimulado';
import { SensoresSimuladosDosJardins } from '@/infraestrutura/sensores/SensoresSimuladosDosJardins';
import { RelogioDoSistema } from '@/infraestrutura/tempo/RelogioDoSistema';
import { EstimadorDeColheitaPorCondicoes } from '@/dominio/regras/EstimadorDeColheitaPorCondicoes';
import { ObterLeiturasRecentes } from '@/aplicacao/casos-de-uso/ObterLeiturasRecentes';
import { Container } from './Container';
import { escolherNotificador } from './escolherNotificador';
import { criarSensorBluetooth } from './criarSensorBluetooth';
import { escolherSensor } from './escolherSensor';
import { escolherToquesNaNotificacao } from './escolherToquesNaNotificacao';

/** Raiz de composição: o único lugar do app que escolhe as implementações concretas. */
export function criarContainer(): Container {
  const armazenamento = new ArmazenamentoComMigracao(AsyncStorage, new MigradorDoArmazenamento(AsyncStorage));
  const plantas = new RepositorioDePlantasAsyncStorage(armazenamento);
  const exclusoesPendentes = new RegistroDeExclusoesPendentesAsyncStorage(armazenamento);
  const jardins = new RepositorioDeJardinsAsyncStorage(armazenamento);
  const regas = new RepositorioDeRegasAsyncStorage(armazenamento);
  const colheitas = new RepositorioDeColheitasAsyncStorage(armazenamento);
  const leituras = new CacheDeLeiturasAsyncStorage(armazenamento);
  const luz = new RegistroDeLuzRecebidaAsyncStorage(armazenamento);
  const avisos = new RepositorioDeAvisosAsyncStorage(armazenamento);
  const desviosEmAberto = new RegistroDeDesviosEmAbertoAsyncStorage(armazenamento);
  const preferencias = new RepositorioDePreferenciasAsyncStorage(armazenamento);
  const especies = new RepositorioDeEspeciesLocal();
  const relogio = new RelogioDoSistema();
  const gerador = new GeradorDeIdentificadorAleatorio();
  // O Expo só embute a variável no app quando ela é lida assim, por extenso.
  const sensor = escolherSensor(process.env.EXPO_PUBLIC_SENSOR, relogio, __DEV__, () =>
    criarSensorBluetooth(armazenamento, relogio),
  );
  const simulados = sensor instanceof SensorSimulado ? new SensoresSimuladosDosJardins(relogio, luz) : null;
  const fontes = new FontesDosJardins(jardins, sensor instanceof CentralDeSensoresBluetooth ? sensor : null, simulados, leituras, luz);
  const notificador = escolherNotificador(Platform.OS);
  const toquesNaNotificacao = escolherToquesNaNotificacao(Platform.OS);
  const obterLuzDoDia = new ObterLuzDoDia(luz, relogio, especies);
  const excluirPlanta = new ExcluirPlanta(plantas, regas, exclusoesPendentes, notificador, colheitas);

  return {
    gerenciarJardins: new GerenciarJardins(jardins, gerador,
      sensor instanceof CentralDeSensoresBluetooth ? sensor : undefined, plantas),
    listarJardim: new ListarJardimVirtual(plantas, especies, sensor, relogio, fontes),
    obterPlanta: new ObterPlantaDoJardim(plantas, especies, sensor, relogio, fontes),
    obterLeituraAtual: new ObterLeituraAtual(sensor, fontes),
    conexaoDoSensor: new AcompanharConexaoDoSensor(sensor, fontes),
    pesquisarEspecies: new PesquisarEspecies(especies),
    cadastrarPlanta: new CadastrarPlanta(plantas, especies, gerador, relogio),
    editarPlanta: new EditarPlanta(plantas),
    excluirPlanta,
    excluirJardim: new ExcluirJardim(jardins, plantas, excluirPlanta),
    registrarRega: new RegistrarRega(regas, gerador, relogio, { plantas, fontes }),
    registrarColheita: new RegistrarColheita(colheitas, plantas, gerador, relogio),
    apagarRegistros: new ApagarRegistros(regas, colheitas),
    compararRendimento: new CompararRendimento(plantas, colheitas, relogio),
    estimadorDeColheita: new EstimadorDeColheitaPorCondicoes(),
    relogio,
    obterLeiturasRecentes: new ObterLeiturasRecentes(leituras),
    obterColheitas: new ObterColheitasDaPlanta(colheitas, relogio),
    obterHistorico: new ObterHistoricoDaPlanta(regas, relogio, especies),
    listarRegas: new ListarRegasDaPlanta(regas, relogio),
    obterLuzDoDia,
    controleDoSensorDeDesenvolvimento: simulados,
    pareamentoDoSensor: sensor instanceof CentralDeSensoresBluetooth ? sensor : null,
    simularSolNaDemonstracao: sensor instanceof CentralDeSensoresBluetooth ? new SimularSolNaDemonstracao(luz, relogio) : null,
    toquesNaNotificacao,
    avaliarLeitura: new AvaliarLeitura(plantas, sensor, notificador, avisos, relogio, fontes, preferencias, {
      desviosEmAberto,
      luzDoDia: obterLuzDoDia,
    }),
    ajustarPreferencias: new AjustarPreferencias(preferencias),
    atualizarLeituras: new AtualizarLeituras(jardins, fontes),
  };
}
