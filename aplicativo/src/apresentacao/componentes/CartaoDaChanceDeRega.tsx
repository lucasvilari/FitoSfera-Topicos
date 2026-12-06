import { StyleSheet, Text, View } from 'react-native';
import { LIMIAR_DO_AVISO_DE_REGA, percentualDaRega } from '@/dominio/regras/RegaPeloModelo';
import { TEXTOS } from '@/textos';
import { CORES, ESPACO, FONTES, RAIO, TEXTO } from '../tema';
import { Cartao } from './Cartao';
import { IconeRegador } from './IconeRegador';

/**
 * A chance, calculada pelo modelo que roda no sensor, de o vaso já precisar de água. Mostra o número, uma barra com
 * a marca do limiar do aviso e, em palavras, o que isso quer dizer. Acima do limiar, o cartão inteiro muda de tom,
 * como o aviso que o app manda.
 */
export function CartaoDaChanceDeRega({ probabilidade }: { probabilidade: number }) {
  const porcento = percentualDaRega(probabilidade);
  const limiar = percentualDaRega(LIMIAR_DO_AVISO_DE_REGA);
  const precisa = probabilidade >= LIMIAR_DO_AVISO_DE_REGA;
  const veredito = precisa ? TEXTOS.chanceDeRega.precisa : TEXTOS.chanceDeRega.naoPrecisa;

  return (
    <Cartao estilo={precisa && estilos.cartaoDeAtencao}>
      <View style={estilos.cabecalho}>
        <View style={estilos.icone}>
          <IconeRegador cor={CORES.acaoRega} tamanho={20} />
        </View>
        <Text style={TEXTO.subtitulo} accessibilityRole="header">
          {TEXTOS.chanceDeRega.titulo}
        </Text>
      </View>

      <View
        style={estilos.progresso}
        accessible
        accessibilityLabel={TEXTOS.chanceDeRega.falado(porcento, veredito.titulo)}
      >
        <View style={estilos.linhaDoValor}>
          <Text style={[estilos.valor, precisa && estilos.valorDeAtencao]}>{TEXTOS.chanceDeRega.porcentagem(porcento)}</Text>
          <Text style={estilos.legenda}>{TEXTOS.chanceDeRega.legenda}</Text>
        </View>

        <View>
          <View style={estilos.trilho}>
            <View
              style={[
                estilos.preenchido,
                precisa && estilos.preenchidoDeAtencao,
                { width: `${Math.max(Math.min(porcento, 100), 2)}%` },
              ]}
            />
          </View>
          <View style={[estilos.marca, { left: `${limiar}%` }]} />
          <Text style={[estilos.textoDaMarca, { left: `${limiar}%` }]}>{TEXTOS.chanceDeRega.limiar(limiar)}</Text>
        </View>
      </View>

      <View style={[estilos.veredito, precisa ? estilos.vereditoDeAtencao : estilos.vereditoTranquilo]}>
        <Text style={estilos.tituloDoVeredito}>{veredito.titulo}</Text>
        <Text style={estilos.textoDoVeredito}>{veredito.texto}</Text>
      </View>

      <Text style={TEXTO.apoio}>{TEXTOS.chanceDeRega.explicacao}</Text>
    </Cartao>
  );
}

const estilos = StyleSheet.create({
  cartaoDeAtencao: { borderColor: CORES.bordaDeAtencao },
  cabecalho: { flexDirection: 'row', alignItems: 'center', gap: ESPACO.pequeno },
  icone: {
    width: 32,
    height: 32,
    borderRadius: RAIO.pilula,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: CORES.fundoDaRega,
  },
  progresso: { gap: ESPACO.pequeno },
  linhaDoValor: { flexDirection: 'row', alignItems: 'baseline', flexWrap: 'wrap', columnGap: ESPACO.pequeno },
  valor: { fontFamily: FONTES.titulo, fontSize: 34, lineHeight: 40, color: CORES.acaoRega },
  valorDeAtencao: { color: CORES.statusAtencao },
  legenda: { flexShrink: 1, fontFamily: FONTES.forte, fontSize: 15, color: CORES.textoApoio },
  trilho: { height: 8, borderRadius: RAIO.pilula, backgroundColor: CORES.bolinhaDePasso, overflow: 'hidden' },
  preenchido: { height: '100%', borderRadius: RAIO.pilula, backgroundColor: CORES.acaoRega },
  preenchidoDeAtencao: { backgroundColor: CORES.statusAtencao },
  marca: {
    position: 'absolute',
    top: -4,
    width: 2,
    height: 16,
    borderRadius: RAIO.fino,
    transform: [{ translateX: -1 }],
    backgroundColor: CORES.texto,
  },
  textoDaMarca: {
    marginTop: ESPACO.curto,
    paddingLeft: ESPACO.minimo,
    fontFamily: FONTES.texto,
    fontSize: 12,
    color: CORES.textoApoio,
  },
  veredito: { gap: ESPACO.fino, padding: ESPACO.medio, borderRadius: RAIO.pequeno, borderWidth: 1 },
  vereditoTranquilo: { backgroundColor: CORES.fundoTranquilo, borderColor: CORES.bordaTranquila },
  vereditoDeAtencao: { backgroundColor: CORES.fundoAtencao, borderColor: CORES.bordaDeAtencao },
  tituloDoVeredito: { fontFamily: FONTES.forte, fontSize: 14.5, color: CORES.texto },
  textoDoVeredito: { fontFamily: FONTES.texto, fontSize: 13.5, lineHeight: 19, color: CORES.texto },
});
