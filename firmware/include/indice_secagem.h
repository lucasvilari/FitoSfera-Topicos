// Índice de secagem e demais atributos do modelo, acumulados desde a última rega.
// Espelha ia/atributos.py: se mudar uma conta aqui, mude lá e treine de novo.
#pragma once
#include <math.h>
#include <stdint.h>
#include "modelo_rega.h"

// Déficit de pressão de vapor (kPa): es = 0,6108 exp(17,27 T / (T + 237,3)); VPD = es (1 - UR/100)
static inline float vpdKpa(float tempC, float umidPct) {
  float es = 0.6108f * expf(17.27f * tempC / (tempC + 237.3f));
  return es * (1.0f - umidPct / 100.0f);
}

struct IndiceSecagem {
  // false até a primeira rega registrada: sem ela não há "desde a rega" e o modelo não opina
  bool ativo = false;
  float horas = 0;          // horas desde a rega
  float somaVpd = 0;        // kPa.h (o índice de secagem da proposta)
  float somaLuz = 0;        // klux.h
  float tempMax = -100;     // °C
  float horasVpdAlto = 0;   // h com VPD > 1,5 kPa
  // índice no momento das últimas regas: o ritmo de secagem deste vaso
  float historico[ATRIB_REGAS_NO_HISTORICO] = {0};
  uint8_t nHistorico = 0;

  void zerar() {
    horas = somaVpd = somaLuz = horasVpdAlto = 0;
    tempMax = -100;
  }

  // Rega registrada pelo app. A primeira só liga a contagem; as seguintes entram no histórico
  void regou() {
    if (ativo) {
      if (nHistorico < ATRIB_REGAS_NO_HISTORICO) {
        historico[nHistorico++] = somaVpd;
      } else {
        for (int i = 1; i < ATRIB_REGAS_NO_HISTORICO; i++) historico[i - 1] = historico[i];
        historico[ATRIB_REGAS_NO_HISTORICO - 1] = somaVpd;
      }
    }
    ativo = true;
    zerar();
  }

  void passo(float tempC, float umidPct, float lux, float dtH) {
    float v = vpdKpa(tempC, umidPct);
    horas += dtH;
    somaVpd += v * dtH;
    somaLuz += lux / 1000.0f * dtH;
    if (tempC > tempMax) tempMax = tempC;
    if (v > ATRIB_LIMIAR_VPD_ALTO) horasVpdAlto += dtH;
  }

  float referencia() const {
    if (nHistorico == 0) return ATRIB_REFERENCIA_INICIAL;
    float s = 0;
    for (int i = 0; i < nHistorico; i++) s += historico[i];
    float r = s / nHistorico;
    return r < 1.0f ? 1.0f : r;
  }

  // Mesma ordem de ia/atributos.py: NOMES
  void vetor(float x[MODELO_N_ATRIBUTOS]) const {
    x[0] = horas;
    x[1] = somaVpd;
    x[2] = somaLuz;
    x[3] = tempMax;
    x[4] = horasVpdAlto;
    x[5] = somaVpd / referencia();
  }
};
