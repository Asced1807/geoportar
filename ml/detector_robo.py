"""
Detección de robo de energía:
  - Compara consumo real del transformador vs suma de consumo declarado por abonados.
  - Usa IsolationForest para detectar anomalías en el patrón horario de carga.
  - Score final = 70% diferencia declarada/real + 30% ratio de anomalías.
"""
from datetime import datetime, timedelta

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy.orm import Session

import models


def analizar_robo_transformador(transformador_id: int, db: Session) -> dict:
    transformador = db.query(models.Transformador).filter(
        models.Transformador.id == transformador_id
    ).first()
    if not transformador:
        return {"error": "Transformador no encontrado"}

    abonados = db.query(models.Abonado).filter(
        models.Abonado.transformador_id == transformador_id,
        models.Abonado.activo == True,
    ).all()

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

    if not lecturas:
        return {
            "transformador_id": transformador_id,
            "nombre": transformador.numero_serie,
            "nivel_riesgo": "SIN_DATOS",
            "score_riesgo": 0,
        }

    # Consumo real: kVA * factor_potencia(0.85) * 1h por lectura = kWh
    consumo_real_kwh = sum(l.carga_actual_kva * 0.85 for l in lecturas)

    # Consumo declarado escalado al período analizado
    total_horas = len(lecturas)
    factor_tiempo = total_horas / (24 * 30)
    consumo_declarado_kwh = sum(a.consumo_mensual_kwh for a in abonados) * factor_tiempo

    diferencia_pct = 0.0
    if consumo_real_kwh > 0:
        diferencia_pct = (consumo_real_kwh - consumo_declarado_kwh) / consumo_real_kwh * 100

    # IsolationForest: detecta patrones horarios anómalos
    anomaly_ratio = 0.0
    if len(lecturas) >= 48:
        max_usuarios = max((l.usuarios_activos for l in lecturas), default=1) or 1
        X = np.array([
            [
                l.carga_actual_kva / transformador.capacidad_kva,
                l.timestamp.hour / 23,
                l.timestamp.weekday() / 6,
                l.usuarios_activos / max_usuarios,
            ]
            for l in lecturas
        ])
        clf = IsolationForest(contamination=0.1, random_state=42, n_estimators=100)
        clf.fit(X)
        scores = clf.decision_function(X)
        anomaly_ratio = float((scores < -0.05).sum()) / len(scores)

    riesgo_diferencia = min(max(diferencia_pct, 0) / 30.0 * 100, 100)
    riesgo_anomalias = min(anomaly_ratio * 200, 100)
    score_final = riesgo_diferencia * 0.7 + riesgo_anomalias * 0.3

    if score_final >= 70:
        nivel = "ALTO"
    elif score_final >= 40:
        nivel = "MEDIO"
    elif score_final >= 15:
        nivel = "BAJO"
    else:
        nivel = "NORMAL"

    return {
        "transformador_id": transformador_id,
        "nombre": transformador.numero_serie,
        "sector": transformador.sector,
        "distribuidora": transformador.distribuidora,
        "total_abonados": len(abonados),
        "consumo_real_kwh": round(consumo_real_kwh, 2),
        "consumo_declarado_kwh": round(consumo_declarado_kwh, 2),
        "diferencia_pct": round(diferencia_pct, 2),
        "anomaly_ratio_pct": round(anomaly_ratio * 100, 2),
        "score_riesgo": round(score_final, 2),
        "nivel_riesgo": nivel,
        "periodo_horas": total_horas,
    }


def ranking_riesgo_robo(db: Session, top_n: int = 30) -> list[dict]:
    transformadores = db.query(models.Transformador).filter(
        models.Transformador.estado == "ACTIVO"
    ).all()
    resultados = []
    for t in transformadores:
        r = analizar_robo_transformador(t.id, db)
        if "error" not in r and r.get("nivel_riesgo") != "SIN_DATOS":
            resultados.append(r)
    resultados.sort(key=lambda x: x["score_riesgo"], reverse=True)
    return resultados[:top_n]
