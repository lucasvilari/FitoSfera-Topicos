// Confere, no PC, que o modelo em C dá a mesma probabilidade do Python
// (CT-25). Os vetores e as probabilidades esperadas vêm do ia/exportar.py.
//
//   g++ -std=c++17 -O2 -I firmware/include firmware/host/teste_modelo.cpp -o teste_modelo
//   ./teste_modelo
//
// Sai com código 1 se alguma diferença passar de 1e-3 (RNF-13).
#include <cmath>
#include <cstdio>

#include "indice_secagem.h"
#include "modelo_rega.h"
#include "modelo_rega_antes.h"
#include "vetores_teste.h"

int main() {
  float difDepois = 0, difAntes = 0;
  for (int i = 0; i < N_VETORES_TESTE; i++) {
    difDepois = fmaxf(difDepois, fabsf(modeloProbabilidade(VETORES_X[i]) - VETORES_P_DEPOIS[i]));
    difAntes = fmaxf(difAntes, fabsf(modeloAntesProbabilidade(VETORES_X[i]) - VETORES_P_ANTES[i]));
  }
  printf("vetores: %d\n", N_VETORES_TESTE);
  printf("diferenca maxima: depois=%g antes=%g\n", difDepois, difAntes);

  // 24 h iguais (32 C, 45 %, 30 klx) depois de uma rega; o atributos.py dá 0,318.
  IndiceSecagem s;
  s.regou();
  for (int h = 0; h < 24; h++) s.passo(32, 45, 30000, 1);
  float x[6];
  s.vetor(x);
  printf("24 h: horas=%.1f vpd=%.3f luz=%.1f tmax=%.1f alto=%.1f rel=%.3f p=%.3f\n",
         x[0], x[1], x[2], x[3], x[4], x[5], modeloProbabilidade(x));

  bool ok = difDepois <= 1e-3f && difAntes <= 1e-3f;
  printf("%s\n", ok ? "OK" : "FALHOU");
  return ok ? 0 : 1;
}
