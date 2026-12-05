/** O contrato BLE do firmware em `firmware/` (README de lá). Mudar algo aqui exige mudar o firmware junto. */
export const CONTRATO_DO_SENSOR = {
  nome: 'FitoSfera',
  servico: 'f1705f3a-0001-4c7e-9a5b-3d0a6e2b9c10',
  leitura: 'f1705f3a-0002-4c7e-9a5b-3d0a6e2b9c10',
  comando: 'f1705f3a-0003-4c7e-9a5b-3d0a6e2b9c10',
  /** `0x01` pede leitura imediata; `0x02, sequência` confirma um pacote novo; `0x03` avisa que a planta foi regada. */
  pedidoDeLeitura: 'AQ==',
  comandoDeConfirmacao: 0x02,
  /** `[0x03]` em base64: zera o índice de secagem no sensor. */
  avisoDeRega: 'Aw==',
  /** O pacote automático novo é emitido a cada minuto. */
  intervaloDeLeituraMs: 60_000,
  /** Idade tolerada para usar a leitura guardada sem provocar uma medição imediata: perder um pacote é normal. */
  idadeMaximaDaLeituraGuardadaMs: 2 * 60_000,
  /** Com três tentativas do DHT11 a cada 5 s, uma resposta que demora mais que isto não vem mais. */
  tempoLimiteDaLeituraMs: 20_000,
} as const;
