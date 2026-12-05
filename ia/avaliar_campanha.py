"""Teste fora da distribuição: o modelo embarcado sobre a campanha real da AP2.

A campanha (dados/mensagens_limpo.csv, na raiz do repositório) tem 24 h de
leituras do próprio nó, a cada 5 min, com o sensor ao sol. O ERA5 é a média de
uma célula de ~30 km; no vaso, a temperatura chegou a 44 °C, acima de tudo o que
o treino viu. Supomos uma rega no início da campanha e sem histórico de regas
(referência inicial). Para cada tipo de vaso do simulador, comparamos a hora em
que ele passa a precisar de água (simulação com o clima medido) com a hora do
primeiro alerta do modelo.

Uso:
    python avaliar_campanha.py   ->  resultados/campanha.json, resultados/campanha.pdf
"""
import csv
import json
import pickle
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from atributos import Acumulador, vpd_kpa
from simulador import KC, LUX_POR_WM2, P_ESTRESSE, VASOS, et0_mm_h

AQUI = Path(__file__).parent
CAMPANHA = AQUI.parent / "dados" / "mensagens_limpo.csv"


def ler_campanha():
    linhas = []
    with CAMPANHA.open() as f:
        for l in csv.DictReader(f):
            if not (l["temp_c"] and l["umid_pct"] and l["lux"]):
                continue
            linhas.append({"hora": datetime.strptime(l["hora_local"], "%Y-%m-%d %H:%M:%S"),
                           "temp_c": float(l["temp_c"]), "umid_pct": float(l["umid_pct"]),
                           "lux": float(l["lux"])})
    return linhas


def main() -> None:
    camp = ler_campanha()
    with (AQUI / "modelos" / "floresta_depois.pkl").open("rb") as f:
        salvo = pickle.load(f)
    modelo, limiar = salvo["modelo"], salvo["limiar"]

    # atributos como o chip acumula, passo a passo
    acc = Acumulador()
    x, horas, vpds = [], [], []
    for i, l in enumerate(camp):
        dt_h = 0.0 if i == 0 else (l["hora"] - camp[i - 1]["hora"]).total_seconds() / 3600
        acc.passo(l["temp_c"], l["umid_pct"], l["lux"], dt_h)
        x.append(acc.vetor())
        horas.append(acc.horas)
        vpds.append(vpd_kpa(l["temp_c"], l["umid_pct"]))
    x = np.array(x, np.float32)
    prob = modelo.predict_proba(x)[:, 1]
    alerta = prob >= limiar
    t_alerta = float(np.array(horas)[alerta][0]) if alerta.any() else None

    vasos = []
    for v in VASOS:
        depl, t_need = 0.0, None
        ad = v.agua_disponivel_l
        for i, l in enumerate(camp):
            dt_h = 0.0 if i == 0 else (l["hora"] - camp[i - 1]["hora"]).total_seconds() / 3600
            rad = l["lux"] / LUX_POR_WM2  # o lux já é o que chega à planta
            et0 = et0_mm_h(l["temp_c"], l["umid_pct"], rad, v.vento_ms)
            ks = 1.0 if depl < P_ESTRESSE * ad else max(0.0, (ad - depl) / ((1 - P_ESTRESSE) * ad))
            depl = min(ad, depl + KC * ks * et0 * v.area_copa_m2 * dt_h)
            if t_need is None and depl >= P_ESTRESSE * ad:
                t_need = horas[i]
        vasos.append({"vaso": v.nome, "horas_ate_precisar": t_need,
                      "depl_final_sobre_limite": round(depl / (P_ESTRESSE * ad), 3)})

    resumo = {"leituras": len(camp), "duracao_h": horas[-1], "limiar": limiar,
              "primeiro_alerta_h": t_alerta, "prob_final": float(prob[-1]),
              "indice_secagem_final_kpah": float(x[-1, 1]), "temp_max_c": float(x[-1, 3]),
              "vasos": vasos}
    (AQUI / "resultados").mkdir(exist_ok=True)
    with (AQUI / "resultados" / "campanha.json").open("w") as f:
        json.dump(resumo, f, indent=2, ensure_ascii=False)
    print(json.dumps({k: v for k, v in resumo.items() if k != "vasos"}, indent=2))
    for v in vasos:
        print(f"  {v['vaso']:26s} precisa após {v['horas_ate_precisar']}  "
              f"depleção/limite={v['depl_final_sobre_limite']:.2f}")

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.3, 3.8), sharex=True)
    t = [l["hora"] for l in camp]
    a1.plot(t, vpds, color="#b03a2e", lw=1)
    a1.set_ylabel("VPD (kPa)")
    a1.axhline(1.5, color="0.5", ls=":", lw=0.8)
    a2.plot(t, prob, color="#1e6b3a", lw=1.2, label="probabilidade (chip)")
    a2.axhline(limiar, color="0.3", ls="--", lw=0.8, label=f"limiar {limiar:.2f}")
    a2.set_ylabel("P(precisa de água)")
    a2.set_ylim(0, 1)
    a2.legend(fontsize=7, loc="upper left")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(AQUI / "resultados" / "campanha.pdf")


if __name__ == "__main__":
    main()
