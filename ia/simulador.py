"""Simulador de balanço hídrico de vasos, para gerar os rótulos "precisa de água".

Não temos medidas de umidade do substrato. Então usamos clima real (ERA5 de
Teresina) e um modelo físico simples de vaso para saber, hora a hora, quanta água
disponível resta. O rótulo é 1 quando a planta já gastou metade da água
disponível (fração p do FAO-56, a partir da qual começa o estresse hídrico).

Modelo:
  * ET0 horária pela equação de Penman-Monteith do FAO-56 (vento fixo, Rn = 0,77 Rs).
  * ETc = Kc * Ks * ET0 * área de copa (1 mm sobre 1 m² = 1 L).
  * Ks = 1 até a depleção chegar a p * AD; depois cai linearmente até 0.
  * Vaso coberto (sem chuva). A rega volta o vaso à capacidade de campo.

Cada vaso combina volume, substrato e exposição à luz. O jardineiro simulado rega
às vezes cedo, às vezes atrasado, para que existam ciclos dos dois tipos.

Uso:
    python simulador.py   ->  dados/amostras.csv (uma linha por hora de cada vaso)
"""
import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path

from atributos import NOMES, Acumulador, pressao_saturacao_kpa

PASTA = Path(__file__).parent / "dados"
LUX_POR_WM2 = 120.0       # eficácia luminosa aproximada da luz solar (lm/W)
LUX_MAX_BH1750 = 120000.0  # fundo de escala com MTreg = 31
P_ESTRESSE = 0.5           # fração p do FAO-56: rótulo = depleção >= p * AD
GAMA = 0.0667              # constante psicrométrica a 85 m de altitude (kPa/°C)
KC = 1.05                  # coeficiente de cultura de folhagem envasada
FATOR_COPA = 1.5           # copa maior que a boca do vaso


@dataclass(frozen=True)
class Vaso:
    nome: str
    volume_l: float
    fracao_agua: float   # água disponível por volume de substrato
    fator_luz: float     # fração da radiação que chega à planta
    vento_ms: float

    @property
    def agua_disponivel_l(self) -> float:
        return self.volume_l * self.fracao_agua

    @property
    def area_copa_m2(self) -> float:
        # cilindro com altura = diâmetro: V = 2 pi r^3
        r = (self.volume_l / 1000.0 / (2 * math.pi)) ** (1 / 3)
        return math.pi * r * r * FATOR_COPA


SUBSTRATOS = {"arenoso": 0.12, "comum": 0.20, "retentor": 0.30}
EXPOSICOES = {"sol": (1.0, 1.0), "meia-sombra": (0.35, 0.5)}
VOLUMES = [1.5, 3.0, 6.0]

VASOS = [
    Vaso(f"{v:g}L-{s}-{e}", v, fa, fl, u)
    for v in VOLUMES
    for s, fa in SUBSTRATOS.items()
    for e, (fl, u) in EXPOSICOES.items()
]


def et0_mm_h(temp_c: float, umid_pct: float, rad_wm2: float, vento_ms: float) -> float:
    """ET0 horária (mm/h), FAO-56 eq. 53, com Rn = 0,77 Rs e G = 0,1/0,5 Rn."""
    es = pressao_saturacao_kpa(temp_c)
    ea = es * umid_pct / 100.0
    delta = 4098.0 * es / (temp_c + 237.3) ** 2
    rn = 0.77 * rad_wm2 * 0.0036  # MJ/m²/h
    g = 0.1 * rn if rn > 0 else 0.5 * rn
    num = 0.408 * delta * (rn - g) + GAMA * (37.0 / (temp_c + 273.0)) * vento_ms * (es - ea)
    den = delta + GAMA * (1 + 0.34 * vento_ms)
    return max(0.0, num / den)


def ler_clima(caminho: Path) -> list[dict]:
    with caminho.open() as f:
        return [{"hora": l["hora"], "temp_c": float(l["temp_c"]), "umid_pct": float(l["umid_pct"]),
                 "rad_wm2": float(l["rad_wm2"])} for l in csv.DictReader(f)]


def lux_do_sensor(rad_wm2: float, vaso: Vaso) -> float:
    return min(LUX_MAX_BH1750, rad_wm2 * LUX_POR_WM2 * vaso.fator_luz)


def simular_vaso(vaso: Vaso, clima: list[dict], semente: int) -> list[dict]:
    """Passo de 1 h. Devolve uma amostra por hora com atributos, rótulo e ciclo."""
    sorteio = random.Random(semente)
    ad = vaso.agua_disponivel_l
    depl = 0.0
    acc = Acumulador()
    ciclo = 0
    # política do jardineiro para o ciclo atual
    cedo, fracao_cedo, atraso_h, horas_em_necessidade = False, 0.0, 0.0, 0.0

    def novo_ciclo():
        nonlocal cedo, fracao_cedo, atraso_h, horas_em_necessidade
        cedo = sorteio.random() < 0.3
        fracao_cedo = sorteio.uniform(0.2, 0.45)
        atraso_h = sorteio.uniform(0.0, 18.0)
        horas_em_necessidade = 0.0

    novo_ciclo()
    amostras = []
    for h in clima:
        lux = lux_do_sensor(h["rad_wm2"], vaso)
        acc.passo(h["temp_c"], h["umid_pct"], lux, 1.0)
        et0 = et0_mm_h(h["temp_c"], h["umid_pct"], h["rad_wm2"] * vaso.fator_luz, vaso.vento_ms)
        ks = 1.0 if depl < P_ESTRESSE * ad else max(0.0, (ad - depl) / ((1 - P_ESTRESSE) * ad))
        depl = min(ad, depl + KC * ks * et0 * vaso.area_copa_m2)
        precisa = depl >= P_ESTRESSE * ad
        amostras.append({"vaso": vaso.nome, "hora": h["hora"], "ciclo": ciclo,
                         **dict(zip(NOMES, acc.vetor())),
                         "agua_rel": round(1 - depl / ad, 4), "precisa_agua": int(precisa)})
        if precisa:
            horas_em_necessidade += 1.0
        regar = (cedo and depl >= fracao_cedo * ad) or (not cedo and precisa and horas_em_necessidade > atraso_h)
        if regar:
            depl = 0.0
            acc.regou()
            ciclo += 1
            novo_ciclo()
    return amostras


def main() -> None:
    clima = ler_clima(PASTA / "clima_teresina.csv")
    todas = []
    for i, vaso in enumerate(VASOS):
        a = simular_vaso(vaso, clima, semente=1000 + i)
        ciclos = a[-1]["ciclo"] + 1
        print(f"{vaso.nome:24s} AD={vaso.agua_disponivel_l:4.2f} L  ciclos={ciclos:4d}  "
              f"dias/ciclo={len(a) / 24 / ciclos:5.2f}  positivos={sum(x['precisa_agua'] for x in a) / len(a):.1%}")
        todas.extend(a)
    with (PASTA / "amostras.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(todas[0].keys()))
        w.writeheader()
        for a in todas:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in a.items()})
    print(f"{len(todas)} amostras -> {PASTA / 'amostras.csv'}")


if __name__ == "__main__":
    main()
