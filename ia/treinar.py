"""Treina e compara os modelos de "precisa de água", com validação por vaso.

Validação: GroupKFold com o vaso como grupo. Nenhum vaso aparece no treino e no
teste do mesmo fold, então o número mede a generalização para um vaso novo
(validação por indivíduo). Há também uma validação por ano (sessão inteira).

Candidatos:
  * regra fixa: alerta quando o índice de secagem (soma do VPD) passa de um
    limiar, ajustado no treino (é a linha de base da proposta);
  * regra personalizada: o mesmo, mas com o índice dividido pela média do
    índice nas últimas regas deste vaso (indice_rel);
  * regressão logística;
  * floresta aleatória "antes" (30 árvores, profundidade 10, float32);
  * floresta aleatória "depois" (podada: 3 atributos, 8 árvores, profundidade 5,
    limiares int16 e folhas uint8, prevista exatamente como no chip).

Uso:
    python treinar.py   ->  resultados/metricas.json, resultados/*.pdf, modelos/*.pkl
"""
import json
import pickle
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, accuracy_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from atributos import NOMES
from quantizar import FlorestaQuantizada

AQUI = Path(__file__).parent
DADOS, RESULT, MODELOS = AQUI / "dados", AQUI / "resultados", AQUI / "modelos"
ANTECEDENCIA_OK_H = 3.0  # alerta até 3 h antes da necessidade ainda conta como acerto
SEMENTE = 42
# poda de atributos da versão embarcada (escolhida pela validação por vaso)
ATRIBUTOS_PODADOS = ["indice_rel", "temp_max_c", "horas_vpd_alto"]


class Regra:
    """Alerta quando um índice passa de um limiar (devolve 0/1 como 'probabilidade')."""

    def __init__(self, coluna: str = "soma_vpd_kpah") -> None:
        self.coluna = NOMES.index(coluna)
        self.limiar = None

    def fit(self, x, y):
        indice = x[:, self.coluna]
        candidatos = np.quantile(indice, np.linspace(0.3, 0.99, 140))
        f1s = [f1_score(y, indice >= c) for c in candidatos]
        self.limiar = float(candidatos[int(np.argmax(f1s))])
        return self

    def predict_proba(self, x):
        p = (x[:, self.coluna] >= self.limiar).astype(float)
        return np.column_stack([1 - p, p])


def selecionar_podados(x):
    return x[:, [NOMES.index(n) for n in ATRIBUTOS_PODADOS]]


def candidatos():
    return {
        "regra_fixa": lambda: Regra("soma_vpd_kpah"),
        "regra_personalizada": lambda: Regra("indice_rel"),
        "regressao_logistica": lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
        "floresta_antes": lambda: RandomForestClassifier(
            n_estimators=30, max_depth=10, min_samples_leaf=50, n_jobs=-1, random_state=SEMENTE),
        "floresta_podada_float": lambda: make_pipeline(
            FunctionTransformer(selecionar_podados),
            RandomForestClassifier(n_estimators=8, max_depth=5, min_samples_leaf=500, n_jobs=-1,
                                   random_state=SEMENTE)),
        "floresta_depois": lambda: FlorestaQuantizada(
            RandomForestClassifier(n_estimators=8, max_depth=5, min_samples_leaf=500, n_jobs=-1,
                                   random_state=SEMENTE),
            colunas=[NOMES.index(n) for n in ATRIBUTOS_PODADOS]),
    }


def melhor_limiar(y, p) -> float:
    if set(np.unique(p)) <= {0.0, 1.0}:
        return 0.5
    grade = np.linspace(0.05, 0.95, 91)
    return float(grade[int(np.argmax([f1_score(y, p >= t) for t in grade]))])


def metricas_amostra(y, alerta) -> dict:
    tn, fp, fn, tp = confusion_matrix(y, alerta, labels=[0, 1]).ravel()
    return {"acuracia": accuracy_score(y, alerta), "precisao": precision_score(y, alerta, zero_division=0),
            "revocacao": recall_score(y, alerta, zero_division=0), "f1": f1_score(y, alerta, zero_division=0),
            "matriz": [[int(tn), int(fp)], [int(fn), int(tp)]]}


def metricas_evento(df: pd.DataFrame, alerta: np.ndarray) -> dict:
    """Por ciclo de rega: acerto, alerta desnecessário ou rega perdida (critério da proposta)."""
    d = df[["vaso", "ciclo", "horas_desde_rega", "precisa_agua"]].copy()
    d["alerta"] = alerta
    acertos = desnecessarios = perdidas = silencio_ok = 0
    antecedencias = []
    for _, c in d.groupby(["vaso", "ciclo"], sort=False):
        h = c["horas_desde_rega"].to_numpy()
        precisa = c["precisa_agua"].to_numpy().astype(bool)
        al = c["alerta"].to_numpy().astype(bool)
        t_alerta = h[al][0] if al.any() else None
        if precisa.any():
            t_need = h[precisa][0]
            if t_alerta is None:
                perdidas += 1
            elif t_alerta >= t_need - ANTECEDENCIA_OK_H:
                acertos += 1
                antecedencias.append(t_alerta - t_need)
            else:
                desnecessarios += 1
        else:  # jardineiro regou antes da necessidade
            if t_alerta is None:
                silencio_ok += 1
            else:
                desnecessarios += 1
    n = acertos + desnecessarios + perdidas + silencio_ok
    return {"ciclos": n, "acertos": acertos, "desnecessarios": desnecessarios, "perdidas": perdidas,
            "silencio_correto": silencio_ok,
            "atraso_mediano_h": float(np.median(antecedencias)) if antecedencias else None}


def validar(nome, fabrica, x, y, grupos, df, dobras) -> dict:
    p_oof = np.zeros(len(y))
    alerta_oof = np.zeros(len(y), dtype=int)
    limiares = []
    for treino, teste in dobras.split(x, y, grupos):
        m = fabrica().fit(x[treino], y[treino])
        t = melhor_limiar(y[treino], m.predict_proba(x[treino])[:, 1])
        limiares.append(t)
        p_oof[teste] = m.predict_proba(x[teste])[:, 1]
        alerta_oof[teste] = p_oof[teste] >= t
    r = metricas_amostra(y, alerta_oof)
    r["por_dobra_f1"] = [float(f1_score(y[te], alerta_oof[te])) for _, te in dobras.split(x, y, grupos)]
    r["limiares"] = limiares
    r["eventos"] = metricas_evento(df, alerta_oof)
    print(f"{nome:22s} acc={r['acuracia']:.3f} P={r['precisao']:.3f} R={r['revocacao']:.3f} "
          f"F1={r['f1']:.3f}±{np.std(r['por_dobra_f1']):.3f}  eventos={r['eventos']}")
    return r, p_oof


def figura_matriz(matriz, titulo, caminho):
    m = np.array(matriz)
    fig, ax = plt.subplots(figsize=(3.4, 3.0))
    ax.imshow(m, cmap="Greens")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{m[i, j]:,}".replace(",", "."), ha="center", va="center",
                    color="white" if m[i, j] > m.max() / 2 else "black")
    ax.set_xticks([0, 1], ["não alerta", "alerta"])
    ax.set_yticks([0, 1], ["não precisa", "precisa"])
    ax.set_xlabel("previsto")
    ax.set_ylabel("real (simulação)")
    ax.set_title(titulo, fontsize=9)
    fig.tight_layout()
    fig.savefig(caminho)
    plt.close(fig)


def main() -> None:
    RESULT.mkdir(exist_ok=True)
    MODELOS.mkdir(exist_ok=True)
    df = pd.read_csv(DADOS / "amostras.csv")
    x = df[NOMES].to_numpy(dtype=np.float32)
    y = df["precisa_agua"].to_numpy()
    grupos = df["vaso"].to_numpy()
    print(f"{len(df)} amostras, {df['vaso'].nunique()} vasos, positivos={y.mean():.1%}")

    resultados = {"amostras": len(df), "vasos": int(df["vaso"].nunique()), "positivos": float(y.mean()),
                  "por_vaso": {}, "por_ano": {}}
    por_vaso = GroupKFold(n_splits=6)
    for nome, fabrica in candidatos().items():
        r, p = validar(nome, fabrica, x, y, grupos, df, por_vaso)
        resultados["por_vaso"][nome] = r
        figura_matriz(r["matriz"], nome.replace("_", " "), RESULT / f"matriz_{nome}.pdf")

    print("\nvalidação por ano (sessão inteira):")
    anos = df["hora"].str[:4].to_numpy()
    for nome in ["regra_fixa", "regra_personalizada", "floresta_depois"]:
        r, _ = validar(nome, candidatos()[nome], x, y, anos, df, GroupKFold(n_splits=3))
        resultados["por_ano"][nome] = r

    # modelos finais, treinados com todos os vasos, para exportar ao firmware
    finais = {}
    for nome in ["regressao_logistica", "floresta_antes", "floresta_depois"]:
        m = candidatos()[nome]().fit(x, y)
        t = melhor_limiar(y, m.predict_proba(x)[:, 1])
        finais[nome] = {"modelo": m, "limiar": t}
        with (MODELOS / f"{nome}.pkl").open("wb") as f:
            pickle.dump({"modelo": m, "limiar": t, "atributos": NOMES}, f)
    resultados["limiar_final"] = {k: v["limiar"] for k, v in finais.items()}
    imp = finais["floresta_antes"]["modelo"].feature_importances_
    resultados["importancia_atributos_floresta_antes"] = dict(zip(NOMES, map(float, imp)))

    with (RESULT / "metricas.json").open("w") as f:
        json.dump(resultados, f, indent=2, ensure_ascii=False)
    print(f"\n-> {RESULT / 'metricas.json'}")


if __name__ == "__main__":
    main()
