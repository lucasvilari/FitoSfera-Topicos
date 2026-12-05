"""Contrato BLE do FitoSfera (versão 3), do lado de quem recebe.

Espelha firmware/src/main.cpp e a seção "Contrato BLE" do README. É usado
pelo gravador (que decodifica o pacote para gravar o CSV) e pelo
qualidade.py (que relê o CSV).

Versão 3 (AP3): pacote de 20 bytes, com a chance de precisar de água no último
byte, comando 0x03 (rega registrada) e envio a cada 1 min. O pacote de 19 bytes
da AP2 continua aceito; nele, prob_pct fica vazio. Para reanalisar a campanha da
AP2, rode o qualidade.py com --periodo 300.
"""

import struct

NOME_BLE = "FitoSfera"
UUID_SERVICO = "f1705f3a-0001-4c7e-9a5b-3d0a6e2b9c10"
UUID_LEITURA = "f1705f3a-0002-4c7e-9a5b-3d0a6e2b9c10"
UUID_COMANDO = "f1705f3a-0003-4c7e-9a5b-3d0a6e2b9c10"

CMD_MEDIR_AGORA = 0x01
CMD_CONFIRMAR = 0x02
CMD_REGOU = 0x03

TAMANHO_PACOTE = 20
TAMANHO_PACOTE_AP2 = 19
# Período do ciclo de medição do firmware (INTERVALO_MS); era 300 s na AP2
PERIODO_S = 60

TEMP_AUSENTE = -32768
UMID_AUSENTE = 0xFFFF
LUX_AUSENTE = 0xFFFFFFFF
PROB_AUSENTE = 0xFF

# uint8 seq, uint16 id do reinício, uint32 lux x min acumulados,
# uint32 segundos sem confirmação, int16 temp, uint16 umid, uint32 lux
_FORMATO = struct.Struct("<BHIIhHI")


def decodificar(dados):
    """Devolve um dicionário com os campos do pacote, ou None se o tamanho
    não for o do contrato. Campos sem leitura vêm como None."""
    if len(dados) not in (TAMANHO_PACOTE, TAMANHO_PACOTE_AP2):
        return None
    dados = bytes(dados)
    seq, boot, acum, sem_sucesso, temp, umid, lux = _FORMATO.unpack(dados[:TAMANHO_PACOTE_AP2])
    prob = dados[19] if len(dados) == TAMANHO_PACOTE else PROB_AUSENTE
    return {
        "seq": seq,
        "id_reinicio": boot,
        "lux_min_acum": acum,
        "seg_sem_sucesso": sem_sucesso,
        "temp_c": None if temp == TEMP_AUSENTE else temp / 100,
        "umid_pct": None if umid == UMID_AUSENTE else umid / 100,
        "lux": None if lux == LUX_AUSENTE else lux,
        "prob_pct": None if prob > 100 else prob,
    }


# Colunas dos arquivos do gravador. O carimbo de tempo é do computador que
# recebeu: o nó não tem relógio.
COLUNAS_MENSAGENS = [
    "ts_recebido", "hora_utc", "endereco", "tamanho", "bytes_hex",
    "seq", "id_reinicio", "lux_min_acum", "seg_sem_sucesso",
    "temp_c", "umid_pct", "lux", "prob_pct",
]
COLUNAS_EVENTOS = ["ts", "hora_utc", "evento", "detalhe"]


def comando_confirmar(seq):
    return bytes([CMD_CONFIRMAR, seq & 0xFF])
