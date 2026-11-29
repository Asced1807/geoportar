"""Predicción en vivo del riesgo de apagón por distribuidora y hora.

Usa el modelo entrenado con datos reales (ml/entrenar_apagones.py), el historial reciente de
potencia no servida (tabla potencia_no_servida, sincronizada desde el OC) y el pronóstico del
clima de Open-Meteo.

Horizonte: el día siguiente al último día COMPLETO publicado por el OC (normalmente "hoy"),
porque el modelo solo usa información con al menos 24 h de antigüedad.
"""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import requests
from sqlalchemy import func
from sqlalchemy.orm import Session

import models
from etl.clima_open_meteo import pronostico
from etl.oc_potencia_no_servida import descargar_dia
from ml import apagones_dataset as ds

DIR_MODELOS = Path(__file__).resolve().parent / "modelos"
_modelo = None
_meta = None


def cargar_modelo():
    global _modelo, _meta
    if _modelo is None:
        ruta = DIR_MODELOS / "apagones_clf.joblib"
        if not ruta.exists():
            raise FileNotFoundError("No hay modelo entrenado. Ejecuta: python -m ml.entrenar_apagones")
        _modelo = joblib.load(ruta)
        _meta = json.loads((DIR_MODELOS / "apagones_meta.json").read_text())
    return _modelo, _meta


def nivel_riesgo(p: float) -> str:
    if p >= 0.6:
        return "ALTO"
    if p >= 0.3:
        return "MEDIO"
    if p >= 0.1:
        return "BAJO"
    return "NORMAL"


# ── Sincronización con el OC ──────────────────────────────────────────────────
def sincronizar(db: Session, dias: int = 40) -> dict:
    """Trae del OC los días que falten (últimos `dias`) y los guarda agregados por familia."""
    ultimo = db.query(func.max(models.PotenciaNoServida.momento)).scalar()
    desde = date.today() - timedelta(days=dias)
    if ultimo is not None:
        desde = max(desde, ultimo.date() + timedelta(days=1))
    nuevos, sesion = 0, requests.Session()
    sesion.headers["User-Agent"] = "Geoportar-RD/1.0"
    dia = desde
    while dia < date.today():
        try:
            filas = descargar_dia(dia, sesion)
        except Exception:
            break  # el OC aún no publicó ese día o no responde: seguimos con lo que hay
        sin_publicar = sum(f["mw"] for f in filas) == 0 and dia >= date.today() - timedelta(days=1)
        if not filas or sin_publicar:
            break  # el día más reciente todavía viene vacío: el OC aún no lo ha publicado
        df = pd.DataFrame(filas)
        df["familia"] = df["causa"].map(ds.GRUPOS_CAUSA).fillna("otros")
        ancho = df.pivot_table(index=["distribuidora", "hora"], columns="familia", values="mw",
                               aggfunc="sum", fill_value=0.0).reset_index()
        for _, r in ancho.iterrows():
            db.add(models.PotenciaNoServida(
                momento=datetime.combine(dia, datetime.min.time()) + timedelta(hours=int(r["hora"])),
                distribuidora=r["distribuidora"],
                mw_total=float(sum(r.get(f, 0.0) for f in ds.FAMILIAS + ["otros"] if f in r)),
                **{f: float(r.get(f, 0.0)) for f in ds.FAMILIAS},
            ))
            nuevos += 1
        db.commit()
        dia += timedelta(days=1)
    return {"filas_nuevas": nuevos, "ultimo_dia": str(dia - timedelta(days=1))}


def _historial(db: Session, dias: int = 40) -> pd.DataFrame:
    desde = datetime.now() - timedelta(days=dias)
    q = db.query(models.PotenciaNoServida).filter(models.PotenciaNoServida.momento >= desde)
    filas = [{
        "distribuidora": x.distribuidora, "momento": x.momento, "mw_total": x.mw_total,
        **{f: getattr(x, f) for f in ds.FAMILIAS},
    } for x in q.all()]
    df = pd.DataFrame(filas)
    if df.empty:
        return df
    df["fecha"] = df["momento"].dt.date.astype(str)
    df["hora"] = df["momento"].dt.hour
    return df


# ── Predicción ────────────────────────────────────────────────────────────────
def predecir(db: Session) -> dict:
    modelo, meta = cargar_modelo()
    hist = _historial(db)
    if hist.empty:
        raise RuntimeError("No hay historial reciente. Ejecuta la sincronización con el OC primero.")

    ultimo_dia = hist["momento"].max().normalize()
    objetivo = ultimo_dia + pd.Timedelta(days=1)

    # Se añade el día objetivo como horas "vacías" (sin dato real todavía) para calcular sus rezagos
    futuro = pd.DataFrame([
        {"distribuidora": d, "momento": objetivo + pd.Timedelta(hours=h), "mw_total": np.nan,
         **{f: np.nan for f in ds.FAMILIAS}}
        for d in ds.DISTRIBUIDORAS for h in range(24)
    ])
    base = pd.concat([hist.drop(columns=["fecha", "hora"]), futuro], ignore_index=True)

    try:
        clima = pronostico(dias=3)
        clima["momento"] = pd.to_datetime(clima["fecha"]) + pd.to_timedelta(clima["hora"], unit="h")
        clima = clima[["distribuidora", "momento", *ds.COLUMNAS_CLIMA]]
        clima_ok = True
    except Exception:
        clima = pd.DataFrame(columns=["distribuidora", "momento", *ds.COLUMNAS_CLIMA])
        clima_ok = False

    datos = ds.construir_features(base, clima)
    datos = datos[datos["momento"] >= objetivo]
    probs = modelo.predict_proba(ds.a_matriz(datos))[:, 1]
    datos = datos.assign(prob=probs)

    salida = {}
    for dist, g in datos.groupby("distribuidora"):
        horas = [{"hora": int(r.hora), "prob": round(float(r.prob), 3), "nivel": nivel_riesgo(float(r.prob))}
                 for r in g.itertuples()]
        p = g["prob"].to_numpy()
        salida[dist] = {
            "horas": horas,
            "prob_max": round(float(p.max()), 3),
            "horas_riesgo_alto": int((p >= 0.6).sum()),
            "horas_esperadas_apagon": round(float(p.sum()), 1),  # suma de probabilidades
            "nivel_dia": nivel_riesgo(float(np.quantile(p, 0.75))),
        }
    return {
        "dia_objetivo": str(objetivo.date()),
        "datos_reales_hasta": str(ultimo_dia.date()),
        "clima_pronostico": clima_ok,
        "umbral_mw": meta["umbral_mw"],
        "modelo": {"entrenado": meta["entrenado"], "metricas_test": meta["metricas_test"]["modelo"]},
        "distribuidoras": salida,
    }
