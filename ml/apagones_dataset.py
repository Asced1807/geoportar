"""Construcción del conjunto de datos de apagones (mismo código para entrenar y para predecir).

Unidad de análisis: una hora en una distribuidora (EDENORTE, EDESUR, EDEESTE).
Variable objetivo: hubo un apagón significativo en esa hora = potencia no servida total
≥ UMBRAL_MW (fuente: Organismo Coordinador del SENI).

Regla clave para que el modelo sea honesto: para predecir el día D solo se usa
información disponible al final del día D-1 (rezagos de 24 h o más), más el calendario
y el clima de la propia hora (en vivo viene del pronóstico; en el entrenamiento se usa el
clima observado, ver limitaciones en la documentación).
"""

from pathlib import Path

import holidays
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
RUTA_PNS = RAIZ / "data" / "oc" / "potencia_no_servida.csv"
RUTA_CLIMA = RAIZ / "data" / "clima" / "clima_horario.csv"

UMBRAL_MW = 10.0  # ~ un circuito de distribución típico; ver justificación en la documentación
DISTRIBUIDORAS = ["EDENORTE", "EDESUR", "EDEESTE"]

# Agrupación de las 14 causas del OC en 4 familias interpretables
GRUPOS_CAUSA = {
    "Mantenimiento Programado": "mantenimiento",
    "Mantenimiento Correctivo": "mantenimiento",
    "Nuevas Instalaciones": "mantenimiento",
    "Déficit de Generacion - Coordinado CCE": "generacion",
    "Falla en Equipo de Generación": "generacion",
    "Gestión de demanda": "generacion",
    "Baja Frecuencia Sistema - Apertura Automatica": "generacion",
    "Baja Frecuencia Sistema - Coordinado CCE": "generacion",
    "Baja Tensión Sistema - Apertura automatica": "transmision",
    "Baja Tensión Sistema - Coordinado con el CCE": "transmision",
    "Salida de Transmisión": "transmision",
    "Sobrecarga - Transmisión": "transmision",
    "Sobrecarga - Distribución": "distribucion",
    "Protección Equipo de Distribución": "distribucion",
}
FAMILIAS = ["mantenimiento", "generacion", "transmision", "distribucion"]

COLUMNAS_CLIMA = ["temperatura", "humedad", "lluvia_mm", "viento_kmh", "rafagas_kmh"]

FEATURES = [
    "hora", "dia_semana", "mes", "es_finde", "es_festivo", "dist_cod",
    # historia reciente (todo con al menos 24 h de antigüedad)
    "mw_lag24", "mw_lag48", "mw_lag168",
    "mw_media_ayer", "mw_max_ayer", "horas_apagon_ayer",
    "mw_media_7d", "frac_apagon_7d", "frac_apagon_misma_hora_7d", "frac_apagon_misma_hora_28d",
    "gen_mwh_ayer", "mant_mwh_ayer", "trans_mwh_ayer", "dist_mwh_ayer",
    "mw_media_30d",
    # clima de la hora
    *COLUMNAS_CLIMA, "lluvia_24h", "rafaga_max_24h",
]


def cargar_pns(ruta: Path = RUTA_PNS) -> pd.DataFrame:
    """Potencia no servida en formato ancho: una fila por distribuidora y hora, columnas por familia."""
    df = pd.read_csv(ruta)
    df = df.drop_duplicates(["fecha", "hora", "distribuidora", "causa"], keep="last")
    df["familia"] = df["causa"].map(GRUPOS_CAUSA).fillna("otros")
    ancho = (
        df.pivot_table(index=["distribuidora", "fecha", "hora"], columns="familia",
                       values="mw", aggfunc="sum", fill_value=0.0)
        .reset_index()
    )
    for fam in FAMILIAS:
        if fam not in ancho:
            ancho[fam] = 0.0
    ancho["mw_total"] = ancho[FAMILIAS + [c for c in ["otros"] if c in ancho]].sum(axis=1)
    ancho["momento"] = pd.to_datetime(ancho["fecha"]) + pd.to_timedelta(ancho["hora"], unit="h")
    return ancho.sort_values(["distribuidora", "momento"]).reset_index(drop=True)


def dias_completos(ruta: Path = RUTA_PNS) -> pd.Series:
    """Cuántas filas tiene cada día (un día completo tiene 42 series × 24 h = 1008)."""
    df = pd.read_csv(ruta, usecols=["fecha"])
    return df["fecha"].value_counts()


def cargar_clima(ruta: Path = RUTA_CLIMA) -> pd.DataFrame:
    c = pd.read_csv(ruta)
    c["momento"] = pd.to_datetime(c["fecha"]) + pd.to_timedelta(c["hora"], unit="h")
    return c[["distribuidora", "momento", *COLUMNAS_CLIMA]]


def construir_features(pns: pd.DataFrame, clima: pd.DataFrame) -> pd.DataFrame:
    """Añade calendario, rezagos y clima. Devuelve una fila por distribuidora y hora."""
    partes = []
    anios = range(pns["momento"].dt.year.min() - 1, pns["momento"].dt.year.max() + 2)
    festivos = set(holidays.country_holidays("DO", years=anios).keys())

    for dist, g in pns.groupby("distribuidora", sort=False):
        # rejilla horaria completa (las horas sin dato quedan como NaN, no como 0)
        g = g.set_index("momento").sort_index()
        rejilla = pd.date_range(g.index.min(), g.index.max(), freq="h")
        g = g.reindex(rejilla)
        g.index.name = "momento"
        g["distribuidora"] = dist
        mw = g["mw_total"]
        apagon = (mw >= UMBRAL_MW).astype(float).where(mw.notna())

        f = pd.DataFrame(index=g.index)
        f["distribuidora"] = dist
        f["mw_total"] = mw
        f["apagon"] = apagon
        f["hora"] = f.index.hour
        f["dia_semana"] = f.index.dayofweek
        f["mes"] = f.index.month
        f["es_finde"] = (f["dia_semana"] >= 5).astype(int)
        f["es_festivo"] = [int(d in festivos) for d in f.index.date]
        f["dist_cod"] = DISTRIBUIDORAS.index(dist) if dist in DISTRIBUIDORAS else -1

        f["mw_lag24"] = mw.shift(24)
        f["mw_lag48"] = mw.shift(48)
        f["mw_lag168"] = mw.shift(168)

        # resúmenes del día anterior completo (D-1), alineados a cada hora del día D
        dia = f.index.normalize()
        diario = pd.DataFrame({
            "media": mw.groupby(dia).mean(),
            "max": mw.groupby(dia).max(),
            "horas": apagon.groupby(dia).sum(min_count=1),
            "gen": g["generacion"].groupby(dia).sum(min_count=1),
            "mant": g["mantenimiento"].groupby(dia).sum(min_count=1),
            "trans": g["transmision"].groupby(dia).sum(min_count=1),
            "dist": g["distribucion"].groupby(dia).sum(min_count=1),
        })
        ayer = diario.shift(1)  # el valor del día D-1 indexado en el día D
        f["mw_media_ayer"] = ayer["media"].reindex(dia).to_numpy()
        f["mw_max_ayer"] = ayer["max"].reindex(dia).to_numpy()
        f["horas_apagon_ayer"] = ayer["horas"].reindex(dia).to_numpy()
        f["gen_mwh_ayer"] = ayer["gen"].reindex(dia).to_numpy()
        f["mant_mwh_ayer"] = ayer["mant"].reindex(dia).to_numpy()
        f["trans_mwh_ayer"] = ayer["trans"].reindex(dia).to_numpy()
        f["dist_mwh_ayer"] = ayer["dist"].reindex(dia).to_numpy()

        # ventanas que terminan hace ≥ 24 h
        mw24 = mw.shift(24)
        ap24 = apagon.shift(24)
        f["mw_media_7d"] = mw24.rolling(168, min_periods=96).mean()
        f["frac_apagon_7d"] = ap24.rolling(168, min_periods=96).mean()
        f["mw_media_30d"] = mw24.rolling(720, min_periods=400).mean()
        # misma hora del día en los últimos 7 / 28 días
        misma = ap24.groupby(f["hora"])
        f["frac_apagon_misma_hora_7d"] = misma.transform(lambda s: s.rolling(7, min_periods=4).mean())
        f["frac_apagon_misma_hora_28d"] = misma.transform(lambda s: s.rolling(28, min_periods=14).mean())
        partes.append(f.reset_index())

    datos = pd.concat(partes, ignore_index=True)
    datos = datos.merge(clima, on=["distribuidora", "momento"], how="left")
    datos = datos.sort_values(["distribuidora", "momento"])
    grupos = datos.groupby("distribuidora")
    datos["lluvia_24h"] = grupos["lluvia_mm"].transform(lambda s: s.rolling(24, min_periods=1).sum())
    datos["rafaga_max_24h"] = grupos["rafagas_kmh"].transform(lambda s: s.rolling(24, min_periods=1).max())
    return datos.reset_index(drop=True)


def preparar(pns: pd.DataFrame | None = None, clima: pd.DataFrame | None = None) -> pd.DataFrame:
    pns = cargar_pns() if pns is None else pns
    clima = cargar_clima() if clima is None else clima
    return construir_features(pns, clima)


def a_matriz(datos: pd.DataFrame) -> np.ndarray:
    return datos[FEATURES].to_numpy(dtype=float)
