// Benchmark do modelo no próprio ESP32 (só com -DMODO_BENCHMARK: pio run -e benchmark).
// Mede, a 80 MHz, a latência da inferência das florestas "antes" e "depois", confere se o
// chip dá as mesmas probabilidades que o Python e mostra o tamanho das tabelas e a memória.
#pragma once
#include <Arduino.h>
#include <esp_heap_caps.h>
#include "modelo_rega.h"
#include "modelo_rega_antes.h"
#include "vetores_teste.h"
#include "indice_secagem.h"

static volatile float sumidouro = 0;  // impede o compilador de descartar as chamadas

template <typename F>
static float medirLatenciaUs(F modelo, int repeticoes) {
  unsigned long t0 = micros();
  for (int r = 0; r < repeticoes; r++) {
    for (int i = 0; i < N_VETORES_TESTE; i++) sumidouro = sumidouro + modelo(VETORES_X[i]);
  }
  return (micros() - t0) / (float)(repeticoes * N_VETORES_TESTE);
}

template <typename F>
static float maiorDiferenca(F modelo, const float* esperado) {
  float pior = 0;
  for (int i = 0; i < N_VETORES_TESTE; i++) {
    float d = fabsf(modelo(VETORES_X[i]) - esperado[i]);
    if (d > pior) pior = d;
  }
  return pior;
}

// Pilha usada por uma chamada: pinta uma área com um padrão, chama, vê quanto foi sobrescrito
static uint32_t pilhaDaInferencia(float (*modelo)(const float*)) {
  UBaseType_t antes = uxTaskGetStackHighWaterMark(NULL);
  sumidouro = sumidouro + modelo(VETORES_X[0]);
  UBaseType_t depois = uxTaskGetStackHighWaterMark(NULL);
  return (antes - depois) * sizeof(StackType_t);
}

static float chamarDepois(const float* x) { return modeloProbabilidade(x); }
static float chamarAntes(const float* x) { return modeloAntesProbabilidade(x); }

static void rodarBenchmark() {
  Serial.printf("# BENCHMARK  cpu=%u MHz  vetores=%d\n", getCpuFrequencyMhz(), N_VETORES_TESTE);

  size_t bytesDepois = sizeof(MODELO_ESCALA) + sizeof(MODELO_INICIO) + sizeof(MODELO_ATRIBUTO) +
                       sizeof(MODELO_LIMIAR) + sizeof(MODELO_ESQ) + sizeof(MODELO_DIR);
  size_t bytesAntes = sizeof(ANTES_INICIO) + sizeof(ANTES_ATRIBUTO) + sizeof(ANTES_LIMIAR) +
                      sizeof(ANTES_ESQ) + sizeof(ANTES_DIR);
  Serial.printf("# tabelas (flash): depois=%u B (%d nos)  antes=%u B (%d nos)\n",
                (unsigned)bytesDepois, MODELO_N_NOS, (unsigned)bytesAntes, ANTES_N_NOS);

  size_t heapAntes = ESP.getFreeHeap();
  float concordaDepois = maiorDiferenca(chamarDepois, VETORES_P_DEPOIS);
  float concordaAntes = maiorDiferenca(chamarAntes, VETORES_P_ANTES);
  Serial.printf("# maior diferenca chip x Python: depois=%.6f  antes=%.6f\n", concordaDepois, concordaAntes);

  medirLatenciaUs(chamarDepois, 2);  // aquece o cache da flash
  float latDepois = medirLatenciaUs(chamarDepois, 200);
  medirLatenciaUs(chamarAntes, 2);
  float latAntes = medirLatenciaUs(chamarAntes, 20);
  Serial.printf("# latencia por inferencia: depois=%.2f us  antes=%.2f us\n", latDepois, latAntes);

  // Custo de atualizar os atributos a cada leitura (VPD + acumulação + vetor)
  IndiceSecagem idx;
  idx.regou();
  float x[MODELO_N_ATRIBUTOS];
  unsigned long t0 = micros();
  for (int i = 0; i < 10000; i++) {
    idx.passo(30.0f + (i % 10), 50.0f, 20000.0f, 1.0f / 60.0f);
    idx.vetor(x);
  }
  float latAtrib = (micros() - t0) / 10000.0f;
  sumidouro = sumidouro + x[5];
  Serial.printf("# latencia dos atributos por leitura: %.2f us\n", latAtrib);

  Serial.printf("# pilha da inferencia: depois=%u B  antes=%u B\n",
                (unsigned)pilhaDaInferencia(chamarDepois), (unsigned)pilhaDaInferencia(chamarAntes));
  Serial.printf("# heap livre: %u B (antes do teste %u B)  heap total %u B  minimo ja visto %u B\n",
                (unsigned)ESP.getFreeHeap(), (unsigned)heapAntes, (unsigned)ESP.getHeapSize(),
                (unsigned)ESP.getMinFreeHeap());
  Serial.printf("# programa na flash: %u B de %u B livres para app\n",
                (unsigned)ESP.getSketchSize(), (unsigned)(ESP.getSketchSize() + ESP.getFreeSketchSpace()));
  Serial.println("# FIM DO BENCHMARK (o firmware segue normalmente)");
}
