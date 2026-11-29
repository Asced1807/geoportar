from contextlib import asynccontextmanager
from typing import Optional

import json
import os
import redis

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from datetime import datetime, timedelta

import models
from database import SessionLocal, engine, Base
from ml.detector_robo import analizar_robo_transformador, ranking_riesgo_robo
from ml.predictor_sobrecarga import predecir_sobrecarga, ranking_sobrecarga


# ── Redis ──────────────────────────────────────────────────────────────────────
# El cliente vive en cache.py (configurado desde config.py / .env) para compartirlo con los routers
from cache import r_cache
from routers.apagones import router as apagones_router
from routers.red import router as red_router


# ── App ────────────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Geoportal Eléctrico RD",
    description="API de monitoreo de transformadores, detección de robo y predicción de sobrecarga",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Módulo de apagones: reportes ciudadanos, sectores y predicción de riesgo
app.include_router(apagones_router)
app.include_router(red_router)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Helpers ────────────────────────────────────────────────────────────────────
def _estado_transformador(t: models.Transformador, db: Session) -> dict:
    desde_24h = datetime.utcnow() - timedelta(hours=24)
    lecturas_24h = (
        db.query(models.LecturaTransformador)
        .filter(
            models.LecturaTransformador.transformador_id == t.id,
            models.LecturaTransformador.timestamp >= desde_24h,
        )
        .all()
    )
    ultima = (
        db.query(models.LecturaTransformador)
        .filter(models.LecturaTransformador.transformador_id == t.id)
        .order_by(desc(models.LecturaTransformador.timestamp))
        .first()
    )
    alertas_count = db.query(models.Alerta).filter(
        models.Alerta.transformador_id == t.id,
        models.Alerta.resuelta == False,
    ).count()

    if ultima:
        carga_max_24h = max((l.carga_actual_kva for l in lecturas_24h), default=ultima.carga_actual_kva)
        carga_pct = (carga_max_24h / t.capacidad_kva) * 100
        carga_actual_kva = carga_max_24h
        if carga_pct >= 90:
            estado_carga, color = "CRITICO", "red"
        elif carga_pct >= 70:
            estado_carga, color = "ADVERTENCIA", "orange"
        else:
            estado_carga, color = "NORMAL", "green"
    else:
        carga_pct, carga_actual_kva, estado_carga, color = 0.0, 0.0, "SIN_DATOS", "gray"

    return {
        "id": t.id,
        "nombre": t.numero_serie,
        "lat": t.latitud,
        "lon": t.longitud,
        "capacidad_kva": t.capacidad_kva,
        "voltaje_primario": t.voltaje_primario,
        "voltaje_secundario": t.voltaje_secundario,
        "distribuidora": t.distribuidora,
        "sector": t.sector,
        "estado": t.estado,
        "carga_actual_kva": round(carga_actual_kva, 2) if ultima else 0.0,
        "carga_pct": round(carga_pct, 1),
        "color": color,
        "estado_carga": estado_carga,
        "alertas_activas": alertas_count,
        "ultima_lectura": ultima.timestamp.isoformat() if ultima else None,
        "usuarios_activos": ultima.usuarios_activos if ultima else 0,
    }


# ── Endpoints: raíz y capas geográficas (existentes) ──────────────────────────
@app.get("/")
def read_root():
    try:
        r_cache.ping()
        redis_status = "Online"
    except Exception as e:
        redis_status = f"Offline ({e})"
    return {"status": "online", "redis_cache": redis_status, "version": "2.0.0"}


@app.get("/mapa/{capa}")
def get_geojson(capa: str, db: Session = Depends(get_db)):
    capa_nombre = capa.lower().strip()
    cache_key = f"geo:{capa_nombre}"
    try:
        cached = r_cache.get(cache_key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass

    tablas = {
        "regiones": models.Region,
        "provincias": models.Provincia,
        "municipios": models.Municipio,
    }
    if capa_nombre not in tablas:
        raise HTTPException(status_code=400, detail="Capa no válida")

    model = tablas[capa_nombre]
    resultados = db.query(
        model.id,
        model.nombre,
        func.ST_AsGeoJSON(func.ST_SimplifyPreserveTopology(model.geometry, 0.001)).label("geom"),
    ).all()

    features = [
        {
            "type": "Feature",
            "properties": {"id": r.id, "nombre": r.nombre},
            "geometry": json.loads(r.geom),
        }
        for r in resultados if r.geom
    ]
    geojson_final = {"type": "FeatureCollection", "name": capa_nombre, "features": features}

    try:
        r_cache.setex(cache_key, 86400, json.dumps(geojson_final))
    except Exception:
        pass

    return geojson_final


# ── Endpoints: Transformadores ─────────────────────────────────────────────────
@app.get("/transformadores/mapa")
def get_transformadores_mapa(
    distribuidora: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(models.Transformador)
    if distribuidora:
        query = query.filter(models.Transformador.distribuidora == distribuidora)
    transformadores = query.all()
    return [_estado_transformador(t, db) for t in transformadores]


@app.get("/transformadores/{transformador_id}")
def get_transformador(transformador_id: int, db: Session = Depends(get_db)):
    t = db.query(models.Transformador).filter(
        models.Transformador.id == transformador_id
    ).first()
    if not t:
        raise HTTPException(status_code=404, detail="Transformador no encontrado")

    abonados = db.query(models.Abonado).filter(
        models.Abonado.transformador_id == transformador_id
    ).all()
    alertas = db.query(models.Alerta).filter(
        models.Alerta.transformador_id == transformador_id,
        models.Alerta.resuelta == False,
    ).order_by(desc(models.Alerta.timestamp)).all()

    estado = _estado_transformador(t, db)
    estado["abonados"] = [
        {
            "id": a.id,
            "nombre": a.nombre,
            "nic": a.nic,
            "consumo_mensual_kwh": a.consumo_mensual_kwh,
            "activo": a.activo,
        }
        for a in abonados
    ]
    estado["alertas"] = [
        {
            "id": al.id,
            "tipo": al.tipo,
            "nivel": al.nivel,
            "descripcion": al.descripcion,
            "timestamp": al.timestamp.isoformat(),
        }
        for al in alertas
    ]
    return estado


@app.get("/transformadores/{transformador_id}/lecturas")
def get_lecturas(
    transformador_id: int,
    ultimas_n: int = 168,
    db: Session = Depends(get_db),
):
    lecturas = (
        db.query(models.LecturaTransformador)
        .filter(models.LecturaTransformador.transformador_id == transformador_id)
        .order_by(desc(models.LecturaTransformador.timestamp))
        .limit(ultimas_n)
        .all()
    )
    return [
        {
            "timestamp": l.timestamp.isoformat(),
            "carga_actual_kva": l.carga_actual_kva,
            "usuarios_activos": l.usuarios_activos,
        }
        for l in reversed(lecturas)
    ]


# ── Endpoints: Alertas ─────────────────────────────────────────────────────────
@app.get("/alertas")
def get_alertas(solo_activas: bool = True, db: Session = Depends(get_db)):
    query = db.query(models.Alerta)
    if solo_activas:
        query = query.filter(models.Alerta.resuelta == False)
    alertas = query.order_by(desc(models.Alerta.timestamp)).limit(200).all()
    return [
        {
            "id": al.id,
            "transformador_id": al.transformador_id,
            "transformador_nombre": al.transformador.numero_serie,
            "distribuidora": al.transformador.distribuidora,
            "sector": al.transformador.sector,
            "tipo": al.tipo,
            "nivel": al.nivel,
            "descripcion": al.descripcion,
            "timestamp": al.timestamp.isoformat(),
            "resuelta": al.resuelta,
        }
        for al in alertas
    ]


@app.post("/alertas/{alerta_id}/resolver")
def resolver_alerta(alerta_id: int, db: Session = Depends(get_db)):
    alerta = db.query(models.Alerta).filter(models.Alerta.id == alerta_id).first()
    if not alerta:
        raise HTTPException(status_code=404, detail="Alerta no encontrada")
    alerta.resuelta = True
    db.commit()
    return {"ok": True, "alerta_id": alerta_id}


# ── Endpoints: Lecturas (telemetría) ──────────────────────────────────────────
class LecturaIn(BaseModel):
    transformador_id: int
    carga_actual_kva: float
    usuarios_activos: int = 0


@app.post("/lecturas")
def crear_lectura(data: LecturaIn, db: Session = Depends(get_db)):
    t = db.query(models.Transformador).filter(
        models.Transformador.id == data.transformador_id
    ).first()
    if not t:
        raise HTTPException(status_code=404, detail="Transformador no encontrado")

    lectura = models.LecturaTransformador(
        transformador_id=data.transformador_id,
        carga_actual_kva=data.carga_actual_kva,
        usuarios_activos=data.usuarios_activos,
        timestamp=datetime.utcnow(),
    )
    db.add(lectura)

    carga_pct = (data.carga_actual_kva / t.capacidad_kva) * 100
    if carga_pct >= 90:
        alerta = models.Alerta(
            transformador_id=t.id,
            tipo="SOBRECARGA",
            nivel="CRITICO" if carga_pct >= 100 else "ADVERTENCIA",
            descripcion=f"Carga al {carga_pct:.1f}% de capacidad ({data.carga_actual_kva} kVA / {t.capacidad_kva} kVA)",
        )
        db.add(alerta)

    db.commit()
    return {"ok": True, "carga_pct": round(carga_pct, 1)}


# ── Endpoints: ML ──────────────────────────────────────────────────────────────
@app.get("/ml/robo/{transformador_id}")
def ml_robo_transformador(transformador_id: int, db: Session = Depends(get_db)):
    return analizar_robo_transformador(transformador_id, db)


@app.get("/ml/robo/ranking/todos")
def ml_robo_ranking(db: Session = Depends(get_db)):
    cache_key = "ml:robo:ranking"
    try:
        cached = r_cache.get(cache_key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass

    resultado = ranking_riesgo_robo(db)

    try:
        r_cache.setex(cache_key, 600, json.dumps(resultado))
    except Exception:
        pass
    return resultado


@app.get("/ml/sobrecarga/{transformador_id}")
def ml_sobrecarga_transformador(transformador_id: int, db: Session = Depends(get_db)):
    return predecir_sobrecarga(transformador_id, db)


@app.get("/ml/sobrecarga/ranking/todos")
def ml_sobrecarga_ranking(db: Session = Depends(get_db)):
    cache_key = "ml:sobrecarga:ranking"
    try:
        cached = r_cache.get(cache_key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass

    resultado = ranking_sobrecarga(db)

    try:
        r_cache.setex(cache_key, 600, json.dumps(resultado))
    except Exception:
        pass
    return resultado


# ── Endpoints: KPIs globales ───────────────────────────────────────────────────
@app.get("/kpis")
def get_kpis(db: Session = Depends(get_db)):
    transformadores = db.query(models.Transformador).all()
    criticos = advertencias = normales = sin_datos = 0
    for t in transformadores:
        e = _estado_transformador(t, db)
        match e["estado_carga"]:
            case "CRITICO":
                criticos += 1
            case "ADVERTENCIA":
                advertencias += 1
            case "NORMAL":
                normales += 1
            case _:
                sin_datos += 1

    alertas_activas = db.query(models.Alerta).filter(
        models.Alerta.resuelta == False
    ).count()
    alertas_robo = db.query(models.Alerta).filter(
        models.Alerta.tipo == "ROBO",
        models.Alerta.resuelta == False,
    ).count()

    return {
        "total_transformadores": len(transformadores),
        "criticos": criticos,
        "advertencias": advertencias,
        "normales": normales,
        "sin_datos": sin_datos,
        "alertas_activas": alertas_activas,
        "alertas_robo_activas": alertas_robo,
    }
