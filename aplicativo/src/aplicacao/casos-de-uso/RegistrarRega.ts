import { Rega } from '@/dominio/modelos/Rega';
import { GeradorDeIdentificador } from '@/dominio/portas/GeradorDeIdentificador';
import { FontesDeJardim } from '@/dominio/portas/FontesDeJardim';
import { Relogio } from '@/dominio/portas/Relogio';
import { RepositorioDePlantas } from '@/dominio/portas/RepositorioDePlantas';
import { RepositorioDeRegas } from '@/dominio/portas/RepositorioDeRegas';
import { DiaDoCalendario, diaDoCalendario, instanteDoDia } from '@/dominio/regras/DiaDoCalendario';

/** Cada motivo vira uma mensagem própria no campo da data. */
export class RegaInvalida extends Error {
  constructor(readonly motivo: 'data-invalida' | 'data-no-futuro') {
    super(`Rega inválida: ${motivo}.`);
    this.name = 'RegaInvalida';
  }
}

/**
 * Registra o cuidado e deixa a política de retenção a cargo do repositório. Sem dia, a rega é de agora; com um dia
 * passado (a pessoa esqueceu de registrar), vale a mesma regra da colheita: o meio-dia daquele dia.
 *
 * A rega de agora também zera o índice de secagem do sensor do jardim, que alimenta o modelo de "precisa de água"
 * (pasta `ia/` do repositório). Uma rega de outro dia não mexe no sensor: o índice já seguiu contando desde então.
 * O sensor é um aviso a mais: se ele falhar, a rega continua registrada.
 */
export class RegistrarRega {
  constructor(
    private readonly regas: RepositorioDeRegas,
    private readonly gerador: GeradorDeIdentificador,
    private readonly relogio: Relogio,
    private readonly sensorDoJardim?: { plantas: RepositorioDePlantas; fontes: FontesDeJardim },
  ) {}

  /** O dia que o campo mostra preenchido: hoje. */
  hoje(): DiaDoCalendario {
    return diaDoCalendario(this.relogio.agora());
  }

  async executar(idPlanta: string, dia?: DiaDoCalendario | 'ilegivel'): Promise<Rega> {
    const agora = this.relogio.agora();
    const regadaEm = instanteDoDia(dia, agora);
    if (regadaEm === 'data-invalida' || regadaEm === 'data-no-futuro') throw new RegaInvalida(regadaEm);
    const rega: Rega = { id: this.gerador.gerar(), idPlanta, regadaEm };
    await this.regas.gravar(rega);
    if (regadaEm.getTime() === agora.getTime()) await this.avisarSensor(idPlanta);
    return rega;
  }

  private async avisarSensor(idPlanta: string): Promise<void> {
    if (this.sensorDoJardim === undefined) return;
    try {
      const planta = await this.sensorDoJardim.plantas.obterPorId(idPlanta);
      if (planta === null) return;
      const sensor = await this.sensorDoJardim.fontes.obter(planta.idJardim);
      await sensor.informarRega?.();
    } catch (falha) {
      console.warn('A rega foi registrada, mas não deu para avisar o sensor.', falha);
    }
  }
}
