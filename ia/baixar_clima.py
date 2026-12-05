"""Baixa o histórico horário de clima de Teresina (reanálise ERA5, via Open-Meteo).

Uso:
    python baixar_clima.py [inicio AAAA-MM-DD] [fim AAAA-MM-DD]

Gera dados/clima_teresina.csv com as colunas:
    hora (local, America/Fortaleza), temp_c, umid_pct, rad_wm2

Só usa a biblioteca padrão: a API é aberta e não pede chave.
"""
import csv
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

LAT, LON = -5.09, -42.80  # Teresina, PI
URL = "https://archive-api.open-meteo.com/v1/archive"
SAIDA = Path(__file__).parent / "dados" / "clima_teresina.csv"


def baixar(inicio: str, fim: str) -> list[dict]:
    parametros = {
        "latitude": LAT,
        "longitude": LON,
        "start_date": inicio,
        "end_date": fim,
        "hourly": "temperature_2m,relative_humidity_2m,shortwave_radiation",
        "timezone": "America/Fortaleza",
    }
    with urllib.request.urlopen(f"{URL}?{urllib.parse.urlencode(parametros)}", timeout=120) as r:
        corpo = json.load(r)
    h = corpo["hourly"]
    linhas = []
    for hora, t, u, rad in zip(h["time"], h["temperature_2m"], h["relative_humidity_2m"],
                               h["shortwave_radiation"]):
        if None in (t, u, rad):
            continue
        linhas.append({"hora": hora, "temp_c": t, "umid_pct": u, "rad_wm2": rad})
    return linhas


def main() -> None:
    inicio = sys.argv[1] if len(sys.argv) > 1 else "2023-01-01"
    fim = sys.argv[2] if len(sys.argv) > 2 else "2025-11-30"
    linhas = baixar(inicio, fim)
    SAIDA.parent.mkdir(exist_ok=True)
    with SAIDA.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["hora", "temp_c", "umid_pct", "rad_wm2"])
        w.writeheader()
        w.writerows(linhas)
    print(f"{len(linhas)} horas de {inicio} a {fim} -> {SAIDA}")


if __name__ == "__main__":
    main()
