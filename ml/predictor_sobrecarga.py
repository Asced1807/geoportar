"""
Predicción de sobrecarga en transformadores:
  - Agrupa lecturas por día y calcula la carga promedio diaria.
  - Ajusta una regresión polinomial de grado 2 sobre esos promedios.
  - Proyecta hacia adelante y determina cuántos días faltan para alcanzar el 90% de capacidad.
"""
from datetime import datetime, timedelta

import numpy as np
from sqlalchemy.orm import Session

import models


def predecir_sobrecarga(transformador_id: int, db: Session) -> dict:
    transformador = db.query(models.Transformador).filter(
        models.Transformador.id == transformador_id
    ).first()
    if not transformador:
        return {"error": "Transformador no encontrado"}

    hace_30_dias = datetime.utcnow() - timedelta(days=30)
    lecturas = (
        db.query(models.LecturaTransformador)
        .filter(
            models.LecturaTransformador.transformador_id == transformador_id,
            models.LecturaTransformador.timestamp >= hace_30_dias,
        )
        .order_by(models.LecturaTransformador.timestamp)
        .all()
    )

    if len(lecturas) < 48:
        return {"error": "Datos insuficientes (mínimo 48 lecturas requeridas)"}

    dias_dict: dict = {}
    for l in lecturas:
        dia = l.timestamp.date()
        dias_dict.setdefault(dia, []).append(l.carga_actual_kva)

    dias_ordenados = sorted(dias_dict.items())
    x = np.array(range(len(dias_ordenados)), dtype=float)
    # Usamos el pico diario: lo que importa es si en algún momento del día
    # el transformador supera su límite, no el promedio.
    y = np.array([np.max(cargas) for _, cargas in dias_ordenados])

    if len(x) < 3:
        return {"error": "Datos insuficientes (mínimo 3 días)"}

    # Tendencia LINEAL: una parábola sobre picos diarios ruidosos se dispara o se desploma al
    # extrapolar (proyectaba bajadas a transformadores que ya están por encima del límite).
    coefs = np.polyfit(x, y, deg=1)
    p = np.poly1d(coefs)

    umbral_kva = transformador.capacidad_kva * 0.9
    carga_actual_pct = float(y[-1]) / transformador.capacidad_kva * 100

    # Proyección 60 días hacia adelante
    x_futuro = np.arange(float(len(x)), float(len(x)) + 61)
    y_futuro = p(x_futuro)

    dias_hasta_sobrecarga = None
    # Si ya pasó del umbral en al menos 3 de los últimos 7 días, ya está en sobrecarga (0 días).
    if int(np.sum(y[-7:] >= umbral_kva)) >= 3:
        dias_hasta_sobrecarga = 0
    for i, carga_pred in enumerate(y_futuro if dias_hasta_sobrecarga is None else []):
        if carga_pred >= umbral_kva:
            dias_hasta_sobrecarga = int(i) + 1
            break

    return {
        "transformador_id": transformador_id,
        "nombre": transformador.numero_serie,
        "distribuidora": transformador.distribuidora,
        "sector": transformador.sector,
        "capacidad_kva": transformador.capacidad_kva,
        "carga_actual_pct": round(float(carga_actual_pct), 1),
        "umbral_critico_kva": round(float(umbral_kva), 2),
        "dias_hasta_sobrecarga": dias_hasta_sobrecarga,
        "riesgo_inminente": dias_hasta_sobrecarga is not None and dias_hasta_sobrecarga <= 30,
        "proyeccion_30d": [
            {
                "dia_futuro": int(i + 1),
                "carga_kva": round(max(0.0, float(y_futuro[i])), 2),
                "carga_pct": round(max(0.0, float(y_futuro[i])) / transformador.capacidad_kva * 100, 1),
            }
            for i in range(min(30, len(y_futuro)))
        ],
        "historico": [
            {
                "dia": int(i),
                "carga_kva": round(float(y[i]), 2),
                "carga_pct": round(float(y[i]) / transformador.capacidad_kva * 100, 1),
            }
            for i in range(len(x))
        ],
    }


def ranking_sobrecarga(db: Session, top_n: int = 30) -> list[dict]:
    transformadores = db.query(models.Transformador).filter(
        models.Transformador.estado == "ACTIVO"
    ).all()
    resultados = []
    for t in transformadores:
        r = predecir_sobrecarga(t.id, db)
        if "error" not in r:
            resultados.append(r)

    con_riesgo = [r for r in resultados if r["dias_hasta_sobrecarga"] is not None]
    sin_riesgo = [r for r in resultados if r["dias_hasta_sobrecarga"] is None]
    con_riesgo.sort(key=lambda x: x["dias_hasta_sobrecarga"])
    sin_riesgo.sort(key=lambda x: x["carga_actual_pct"], reverse=True)
    return (con_riesgo + sin_riesgo)[:top_n]
