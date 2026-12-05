"""Floresta aleatória em formato plano, em float32 ou quantizada, igual à do chip.

A versão quantizada guarda:
  * atributos e limiares como int16, depois de multiplicar cada atributo por uma
    escala fixa (escala = 32000 / (1,5 * máximo visto no treino));
  * a probabilidade de cada folha como uint8 (0..255).

predict_proba percorre as árvores exatamente como o código C gerado por
exportar.py, então as métricas da versão "depois" são as do chip.
"""
from dataclasses import dataclass

import numpy as np


@dataclass
class FlorestaPlana:
    atributo: np.ndarray   # int8, -1 nas folhas
    limiar: np.ndarray     # float32 ou int16 (nas folhas: valor da folha)
    esq: np.ndarray        # uint16, índice dentro da árvore
    dir: np.ndarray        # uint16
    inicio: np.ndarray     # uint16/uint32, primeiro nó de cada árvore

    @property
    def nos(self) -> int:
        return len(self.atributo)


def achatar(floresta, escala=None, colunas=None) -> FlorestaPlana:
    """Converte as árvores do scikit-learn; com escala, quantiza (int16 + folha uint8).

    colunas mapeia o índice do atributo na floresta para o índice no vetor completo
    (a floresta podada só vê alguns atributos, mas o chip passa o vetor inteiro).
    """
    atr, lim, esq, dir_, inicio = [], [], [], [], []
    for est in floresta.estimators_:
        t = est.tree_
        inicio.append(len(atr))
        for n in range(t.node_count):
            folha = t.children_left[n] == -1
            if folha:
                contagem = t.value[n][0]
                p1 = float(contagem[1] / contagem.sum()) if len(contagem) > 1 else 0.0
                atr.append(-1)
                lim.append(round(p1 * 255) if escala is not None else p1)
                esq.append(0)
                dir_.append(0)
            else:
                f = int(t.feature[n]) if colunas is None else int(colunas[t.feature[n]])
                atr.append(f)
                if escala is not None:
                    # x <= thr  <=>  round(x*esc) <= floor(thr*esc) (aproximação usada no chip)
                    lim.append(int(np.clip(np.floor(t.threshold[n] * escala[f]), -32768, 32767)))
                else:
                    lim.append(float(t.threshold[n]))
                esq.append(int(t.children_left[n]))
                dir_.append(int(t.children_right[n]))
    tipo = np.int16 if escala is not None else np.float32
    return FlorestaPlana(np.array(atr, np.int8), np.array(lim, tipo), np.array(esq, np.uint16),
                         np.array(dir_, np.uint16), np.array(inicio, np.uint32))


def quantizar_entrada(x: np.ndarray, escala: np.ndarray) -> np.ndarray:
    return np.clip(np.rint(x * escala), -32768, 32767).astype(np.int16)


def prever_plana(p: FlorestaPlana, x: np.ndarray, quantizada: bool) -> np.ndarray:
    """Média das folhas, percorrendo nó a nó (vetorizado por amostra)."""
    n = len(x)
    soma = np.zeros(n, dtype=np.float64)
    linhas = np.arange(n)
    for ini in p.inicio.astype(np.int64):
        no = np.zeros(n, dtype=np.int64)
        while True:
            g = ini + no
            f = p.atributo[g]
            ativo = f >= 0
            if not ativo.any():
                break
            fa = np.where(ativo, f, 0).astype(np.int64)
            vai_esq = x[linhas, fa] <= p.limiar[g]
            prox = np.where(vai_esq, p.esq[g], p.dir[g]).astype(np.int64)
            no = np.where(ativo, prox, no)
        folha = p.limiar[ini + no].astype(np.float64)
        soma += folha / 255.0 if quantizada else folha
    return soma / len(p.inicio)


class FlorestaQuantizada:
    """Envolve um RandomForestClassifier: treina em float e prevê como o chip.

    colunas: índices dos atributos usados (poda de atributos); None usa todos.
    """

    def __init__(self, floresta, colunas=None) -> None:
        self.floresta = floresta
        self.colunas = colunas
        self.escala = None
        self.plana = None

    def fit(self, x, y):
        x = np.asarray(x, np.float32)
        sub = x if self.colunas is None else x[:, self.colunas]
        self.floresta.fit(sub, y)
        maximo = np.maximum(np.abs(x).max(axis=0), 1e-6)
        self.escala = (32000.0 / (1.5 * maximo)).astype(np.float32)
        self.plana = achatar(self.floresta, self.escala, self.colunas)
        return self

    @property
    def feature_importances_(self):
        imp = np.zeros(len(self.escala))
        cols = range(len(imp)) if self.colunas is None else self.colunas
        imp[list(cols)] = self.floresta.feature_importances_
        return imp

    def predict_proba(self, x):
        p = prever_plana(self.plana, quantizar_entrada(np.asarray(x, np.float32), self.escala), True)
        return np.column_stack([1 - p, p])
