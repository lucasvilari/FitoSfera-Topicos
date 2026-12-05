"""Gera os cabeçalhos C dos modelos para o firmware (firmware/include/).

  * modelo_rega.h        floresta "depois" (podada e quantizada): a que roda no nó
  * modelo_rega_antes.h  floresta "antes" (float32), só para o benchmark
  * vetores_teste.h      entradas do conjunto de dados + saídas do Python, para o
                         benchmark conferir no chip que a conta é a mesma

Uso:
    python exportar.py
"""
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from atributos import LIMIAR_VPD_ALTO, NOMES, REFERENCIA_INICIAL, REGAS_NO_HISTORICO
from quantizar import achatar

AQUI = Path(__file__).parent
DESTINO = AQUI.parent / "firmware" / "include"
N_VETORES = 64
AVISO = "// Gerado por ia/exportar.py a partir de ia/modelos/. Não edite à mão.\n"


def flt(v, digitos=9) -> str:
    """Literal float de C: sempre com ponto ou expoente antes do sufixo f."""
    t = f"{float(v):.{digitos}g}"
    return (t if ("." in t or "e" in t or "n" in t) else t + ".0") + "f"


def lista(valores, fmt="{}", por_linha=16) -> str:
    itens = [fmt(v) if callable(fmt) else fmt.format(v) for v in valores]
    linhas = [", ".join(itens[i:i + por_linha]) for i in range(0, len(itens), por_linha)]
    return "{\n  " + ",\n  ".join(linhas) + "\n}"


def cabecalho_depois(m, limiar) -> str:
    p = m.plana
    maior_arvore = int(np.diff(np.append(p.inicio, p.nos)).max())
    assert maior_arvore <= 255, "índices de filho não cabem em uint8"
    return f"""{AVISO}#pragma once
#include <stdint.h>
#include <math.h>

// Floresta aleatória podada e quantizada: {len(p.inicio)} árvores, {p.nos} nós.
// Atributos usados: {", ".join(n for n in NOMES if NOMES.index(n) in set(p.atributo[p.atributo >= 0].tolist()))}.
// Entrada: o vetor completo de {len(NOMES)} atributos (ordem de ia/atributos.py).
#define MODELO_N_ATRIBUTOS {len(NOMES)}
#define MODELO_N_ARVORES {len(p.inicio)}
#define MODELO_N_NOS {p.nos}
#define MODELO_LIMIAR_ALERTA {limiar:.4f}f

#define ATRIB_LIMIAR_VPD_ALTO {LIMIAR_VPD_ALTO}f
#define ATRIB_REGAS_NO_HISTORICO {REGAS_NO_HISTORICO}
#define ATRIB_REFERENCIA_INICIAL {REFERENCIA_INICIAL}f

static const float MODELO_ESCALA[MODELO_N_ATRIBUTOS] = {lista(m.escala, "{:.6f}f")};
static const uint16_t MODELO_INICIO[MODELO_N_ARVORES] = {lista(p.inicio)};
static const int8_t MODELO_ATRIBUTO[MODELO_N_NOS] = {lista(p.atributo)};
// limiar int16 nos nós internos; probabilidade x255 nas folhas
static const int16_t MODELO_LIMIAR[MODELO_N_NOS] = {lista(p.limiar)};
static const uint8_t MODELO_ESQ[MODELO_N_NOS] = {lista(p.esq)};
static const uint8_t MODELO_DIR[MODELO_N_NOS] = {lista(p.dir)};

// Probabilidade de "precisa de água", 0..1
static inline float modeloProbabilidade(const float x[MODELO_N_ATRIBUTOS]) {{
  int16_t q[MODELO_N_ATRIBUTOS];
  for (int i = 0; i < MODELO_N_ATRIBUTOS; i++) {{
    long v = lrintf(x[i] * MODELO_ESCALA[i]);
    q[i] = (int16_t)(v > 32767 ? 32767 : (v < -32768 ? -32768 : v));
  }}
  uint32_t soma = 0;
  for (int a = 0; a < MODELO_N_ARVORES; a++) {{
    const uint16_t base = MODELO_INICIO[a];
    uint16_t no = 0;
    while (MODELO_ATRIBUTO[base + no] >= 0) {{
      const uint16_t g = base + no;
      no = (q[MODELO_ATRIBUTO[g]] <= MODELO_LIMIAR[g]) ? MODELO_ESQ[g] : MODELO_DIR[g];
    }}
    soma += (uint16_t)MODELO_LIMIAR[base + no];
  }}
  return soma / (255.0f * MODELO_N_ARVORES);
}}
"""


def cabecalho_antes(floresta) -> str:
    p = achatar(floresta)
    return f"""{AVISO}#pragma once
#include <stdint.h>

// Floresta aleatória ANTES da otimização: {len(p.inicio)} árvores, {p.nos} nós, float32.
// Só entra no firmware de benchmark (-DMODO_BENCHMARK).
#define ANTES_N_ARVORES {len(p.inicio)}
#define ANTES_N_NOS {p.nos}

static const uint32_t ANTES_INICIO[ANTES_N_ARVORES] = {lista(p.inicio)};
static const int8_t ANTES_ATRIBUTO[ANTES_N_NOS] = {lista(p.atributo)};
// limiar nos nós internos; probabilidade nas folhas
static const float ANTES_LIMIAR[ANTES_N_NOS] = {lista(p.limiar, flt, 8)};
static const uint16_t ANTES_ESQ[ANTES_N_NOS] = {lista(p.esq)};
static const uint16_t ANTES_DIR[ANTES_N_NOS] = {lista(p.dir)};

static inline float modeloAntesProbabilidade(const float* x) {{
  float soma = 0;
  for (int a = 0; a < ANTES_N_ARVORES; a++) {{
    const uint32_t base = ANTES_INICIO[a];
    uint32_t no = 0;
    while (ANTES_ATRIBUTO[base + no] >= 0) {{
      const uint32_t g = base + no;
      no = (x[ANTES_ATRIBUTO[g]] <= ANTES_LIMIAR[g]) ? ANTES_ESQ[g] : ANTES_DIR[g];
    }}
    soma += ANTES_LIMIAR[base + no];
  }}
  return soma / ANTES_N_ARVORES;
}}
"""


def cabecalho_vetores(depois, antes, x) -> str:
    p_depois = depois.predict_proba(x)[:, 1]
    p_antes = antes.predict_proba(x)[:, 1]
    linhas = ",\n  ".join("{" + ", ".join(flt(v, 7) for v in linha) + "}" for linha in x)
    return f"""{AVISO}#pragma once

// {len(x)} amostras sorteadas do conjunto simulado e o que o Python previu para elas.
#define N_VETORES_TESTE {len(x)}
static const float VETORES_X[N_VETORES_TESTE][{x.shape[1]}] = {{
  {linhas}
}};
static const float VETORES_P_DEPOIS[N_VETORES_TESTE] = {lista(p_depois, "{:.6f}f", 8)};
static const float VETORES_P_ANTES[N_VETORES_TESTE] = {lista(p_antes, "{:.6f}f", 8)};
"""


def main() -> None:
    def carregar(nome):
        with (AQUI / "modelos" / f"{nome}.pkl").open("rb") as f:
            return pickle.load(f)

    depois, antes = carregar("floresta_depois"), carregar("floresta_antes")
    DESTINO.mkdir(exist_ok=True)
    (DESTINO / "modelo_rega.h").write_text(cabecalho_depois(depois["modelo"], depois["limiar"]))
    (DESTINO / "modelo_rega_antes.h").write_text(cabecalho_antes(antes["modelo"]))

    df = pd.read_csv(AQUI / "dados" / "amostras.csv")
    amostra = df.sample(N_VETORES, random_state=7)
    x = amostra[NOMES].to_numpy(np.float32)
    (DESTINO / "vetores_teste.h").write_text(cabecalho_vetores(depois["modelo"], antes["modelo"], x))

    pd_ = depois["modelo"].plana
    pa = achatar(antes["modelo"])
    bytes_depois = pd_.nos * (1 + 2 + 1 + 1) + 2 * len(pd_.inicio) + 4 * len(NOMES)
    bytes_antes = pa.nos * (1 + 4 + 2 + 2) + 4 * len(pa.inicio)
    print(f"depois: {pd_.nos} nós, ~{bytes_depois} B de tabelas; antes: {pa.nos} nós, ~{bytes_antes} B")
    print(f"-> {DESTINO}")


if __name__ == "__main__":
    main()
