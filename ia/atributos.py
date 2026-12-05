"""Atributos do modelo, iguais aos que o firmware acumula no ESP32.

Mantenha este arquivo e firmware/src/indice_secagem.h em sincronia: o modelo
treinado aqui só vale no chip se as contas forem as mesmas.
"""
import math

# Ordem dos atributos no vetor de entrada do modelo (e no firmware).
NOMES = [
    "horas_desde_rega",   # h desde a última rega registrada
    "soma_vpd_kpah",      # integral do VPD desde a rega (kPa.h) = índice de secagem
    "soma_luz_klxh",      # integral da luz desde a rega (klux.h)
    "temp_max_c",         # maior temperatura desde a rega (°C)
    "horas_vpd_alto",     # tempo com VPD > LIMIAR_VPD_ALTO desde a rega (h)
    "indice_rel",         # soma_vpd / média do índice nas últimas regas (ritmo deste vaso)
]
LIMIAR_VPD_ALTO = 1.5   # kPa, proposta de IA (seção 5)
REGAS_NO_HISTORICO = 3  # quantas regas entram na referência do vaso
REFERENCIA_INICIAL = 60.0  # kPa.h, usada até haver histórico de regas


def pressao_saturacao_kpa(temp_c: float) -> float:
    """Equação de Tetens, como na proposta: es = 0,6108 exp(17,27 T / (T + 237,3))."""
    return 0.6108 * math.exp(17.27 * temp_c / (temp_c + 237.3))


def vpd_kpa(temp_c: float, umid_pct: float) -> float:
    """Déficit de pressão de vapor: VPD = es (1 - UR/100)."""
    return pressao_saturacao_kpa(temp_c) * (1.0 - umid_pct / 100.0)


class Acumulador:
    """Acumula os atributos entre regas, passo a passo (o firmware faz o mesmo a cada leitura)."""

    def __init__(self) -> None:
        self.historico: list[float] = []  # índice de secagem no momento de cada rega
        self.zerar()

    def regou(self) -> None:
        """Rega registrada: guarda o índice atual no histórico e zera a contagem."""
        self.historico = (self.historico + [self.soma_vpd])[-REGAS_NO_HISTORICO:]
        self.zerar()

    @property
    def referencia(self) -> float:
        if not self.historico:
            return REFERENCIA_INICIAL
        return max(1.0, sum(self.historico) / len(self.historico))

    def zerar(self) -> None:
        self.horas = 0.0
        self.soma_vpd = 0.0
        self.soma_luz = 0.0
        self.temp_max = -100.0
        self.horas_vpd_alto = 0.0

    def passo(self, temp_c: float, umid_pct: float, lux: float, dt_h: float) -> None:
        v = vpd_kpa(temp_c, umid_pct)
        self.horas += dt_h
        self.soma_vpd += v * dt_h
        self.soma_luz += lux / 1000.0 * dt_h
        self.temp_max = max(self.temp_max, temp_c)
        if v > LIMIAR_VPD_ALTO:
            self.horas_vpd_alto += dt_h

    def vetor(self) -> list[float]:
        return [self.horas, self.soma_vpd, self.soma_luz, self.temp_max, self.horas_vpd_alto,
                self.soma_vpd / self.referencia]
