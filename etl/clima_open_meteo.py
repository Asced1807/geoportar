"""Clima horario REAL (histórico) y pronóstico desde Open-Meteo (gratis, sin clave).

Un punto representativo por zona de cada distribuidora:
  EDESUR   → Santo Domingo (Distrito Nacional, oeste)
  EDEESTE  → Santo Domingo Este
  EDENORTE → Santiago de los Caballeros

Histórico: archive-api.open-meteo.com (reanálisis ERA5).  Pronóstico: api.open-meteo.com.

Uso:
    python -m etl.clima_open_meteo --desde 2019-01-01 --hasta 2026-11-28
"""

import argparse
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

PUNTOS = {
    "EDESUR": (18.4700, -69.9500),
    "EDEESTE": (18.4900, -69.8500),
    "EDENORTE": (19.4500, -70.6900),
}
VARIABLES = ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "wind_gusts_10m"]
NOMBRES = {
    "temperature_2m": "temperatura",
    "relative_humidity_2m": "humedad",
    "precipitation": "lluvia_mm",
    "wind_speed_10m": "viento_kmh",
    "wind_gusts_10m": "rafagas_kmh",
}
SALIDA = Path(__file__).resolve().parent.parent / "data" / "clima" / "clima_horario.csv"


def _a_tabla(json_resp: dict, distribuidora: str) -> pd.DataFrame:
    h = json_resp["hourly"]
    df = pd.DataFrame({"momento": pd.to_datetime(h["time"])})
    for v in VARIABLES:
        df[NOMBRES[v]] = h[v]
    df["distribuidora"] = distribuidora
    df["fecha"] = df["momento"].dt.date.astype(str)
    df["hora"] = df["momento"].dt.hour
    return df.drop(columns="momento")


def historico(desde: str, hasta: str) -> pd.DataFrame:
    partes = []
    for dist, (lat, lon) in PUNTOS.items():
        r = requests.get(
            "https://archive-api.open-meteo.com/v1/archive",
            params={
                "latitude": lat, "longitude": lon, "start_date": desde, "end_date": hasta,
                "hourly": ",".join(VARIABLES), "timezone": "America/Santo_Domingo",
            },
            timeout=120,
        )
        r.raise_for_status()
        partes.append(_a_tabla(r.json(), dist))
    return pd.concat(partes, ignore_index=True)


def pronostico(dias: int = 2) -> pd.DataFrame:
    """Pronóstico horario de los próximos días (para predecir en vivo)."""
    partes = []
    for dist, (lat, lon) in PUNTOS.items():
        r = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat, "longitude": lon, "forecast_days": dias,
                "hourly": ",".join(VARIABLES), "timezone": "America/Santo_Domingo",
            },
            timeout=30,
        )
        r.raise_for_status()
        partes.append(_a_tabla(r.json(), dist))
    return pd.concat(partes, ignore_index=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--desde", default="2019-01-01")
    p.add_argument("--hasta", default=(date.today() - timedelta(days=2)).isoformat())
    args = p.parse_args()
    df = historico(args.desde, args.hasta)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(SALIDA, index=False)
    print(f"Guardadas {len(df):,} horas de clima en {SALIDA}")


if __name__ == "__main__":
    main()
