import { Leitura } from '../modelos/Leitura';

/**
 * A partir desta chance o app avisa que o vaso provavelmente precisa de água. É o limiar escolhido no
 * treino do modelo (`ia/treinar.py`) e gravado no firmware como `MODELO_LIMIAR_ALERTA`
 * (`firmware/include/modelo_rega.h`): mudar um exige mudar o outro.
 */
export const LIMIAR_DO_AVISO_DE_REGA = 0.32;

/** Null quando o sensor não mandou a probabilidade (sem modelo ou sem rega de referência). */
export function precisaDeAguaPeloModelo(leitura: Leitura): boolean | null {
  if (leitura.probabilidadeDeRega === undefined) return null;
  return leitura.probabilidadeDeRega >= LIMIAR_DO_AVISO_DE_REGA;
}

/** A chance em porcentagem inteira, para os textos. */
export function percentualDaRega(probabilidade: number): number {
  return Math.round(probabilidade * 100);
}
