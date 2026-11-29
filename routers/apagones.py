"""Endpoints del módulo de apagones: sectores, reportes ciudadanos, histórico real y predicción."""

import json
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from geoalchemy2.shape import from_shape
from pydantic import BaseModel, Field, model_validator
from shapely.geometry import Point
from sqlalchemy import func
from sqlalchemy.orm import Session

import cache
import models
from database import get_db
from ml import predictor_apagones

router = APIRouter(prefix="/apagones", tags=["Apagones"])


# ── Esquemas ──────────────────────────────────────────────────────────────────
class ReporteIn(BaseModel):
    sector_id: int
    inicio: datetime
    fin: Optional[datetime] = None
    programado: bool = False
    postes_mal_estado: bool = False
    cables_colgando: bool = False
    transformador_danado: bool = False
    conexiones_irregulares: bool = False
    comentario: Optional[str] = Field(default=None, max_length=500)
    latitud: Optional[float] = Field(default=None, ge=17.3, le=20.1)    # dentro de RD
    longitud: Optional[float] = Field(default=None, ge=-72.1, le=-68.2)

    @model_validator(mode="after")
    def validar_fechas(self):
        if self.fin and self.fin < self.inicio:
            raise ValueError("La hora de fin no puede ser anterior al inicio")
        if self.inicio > datetime.now() + timedelta(minutes=10):
            raise ValueError("No se puede reportar un apagón en el futuro")
        return self


def _duracion_h(r: models.ReporteApagon) -> Optional[float]:
    return round((r.fin - r.inicio).total_seconds() / 3600, 2) if r.fin else None


# ── Sectores ──────────────────────────────────────────────────────────────────
@router.get("/sectores")
def sectores_geojson(dias: int = Query(30, ge=1, le=365), db: Session = Depends(get_db)):
    """Polígonos de los sectores con el resumen de reportes ciudadanos y el riesgo del modelo."""
    clave = f"apagones:sectores:{dias}"
    if (c := cache.leer(clave)) is not None:
        return c

    desde = datetime.now() - timedelta(days=dias)
    filas = db.query(
        models.Sector.id, models.Sector.nombre, models.Sector.municipio, models.Sector.distribuidora,
        func.ST_AsGeoJSON(models.Sector.geometry).label("geom"),
    ).all()
    stats = {
        sid: (n, horas) for sid, n, horas in db.query(
            models.ReporteApagon.sector_id,
            func.count(models.ReporteApagon.id),
            func.sum(func.extract("epoch", models.ReporteApagon.fin - models.ReporteApagon.inicio) / 3600.0),
        ).filter(models.ReporteApagon.inicio >= desde).group_by(models.ReporteApagon.sector_id).all()
    }
    try:
        pred = predictor_apagones.predecir(db)["distribuidoras"]
    except Exception:
        pred = {}

    features = []
    for f in filas:
        n, horas = stats.get(f.id, (0, None))
        p_dist = pred.get(f.distribuidora or "", {})
        features.append({
            "type": "Feature",
            "geometry": json.loads(f.geom),
            "properties": {
                "id": f.id, "nombre": f.nombre, "municipio": f.municipio,
                "distribuidora": f.distribuidora,
                "reportes": int(n), "horas_sin_luz": round(float(horas or 0), 1),
                "riesgo_nivel": p_dist.get("nivel_dia", "SIN_DATOS"),
                "riesgo_prob_max": p_dist.get("prob_max"),
            },
        })
    resultado = {"type": "FeatureCollection", "features": features, "dias": dias}
    cache.guardar(clave, resultado, 600)
    return resultado


# ── Reportes ciudadanos ───────────────────────────────────────────────────────
@router.post("/reportes", status_code=201)
def crear_reporte(data: ReporteIn, db: Session = Depends(get_db)):
    sector = db.get(models.Sector, data.sector_id)
    if not sector:
        raise HTTPException(404, "Sector no encontrado")
    ubic = None
    if data.latitud is not None and data.longitud is not None:
        ubic = from_shape(Point(data.longitud, data.latitud), srid=4326)
    r = models.ReporteApagon(
        sector_id=data.sector_id, inicio=data.inicio, fin=data.fin, programado=data.programado,
        postes_mal_estado=data.postes_mal_estado, cables_colgando=data.cables_colgando,
        transformador_danado=data.transformador_danado, conexiones_irregulares=data.conexiones_irregulares,
        comentario=data.comentario, ubicacion=ubic, fuente="ciudadano",
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    cache.borrar_prefijo("apagones:")
    return {"id": r.id, "mensaje": f"Reporte guardado para {sector.nombre}"}


@router.get("/reportes")
def listar_reportes(sector_id: Optional[int] = None, dias: int = Query(30, ge=1, le=365),
                    incluir_prueba: bool = False, db: Session = Depends(get_db)):
    q = db.query(models.ReporteApagon, models.Sector.nombre).join(models.Sector).filter(
        models.ReporteApagon.inicio >= datetime.now() - timedelta(days=dias))
    if sector_id:
        q = q.filter(models.ReporteApagon.sector_id == sector_id)
    if not incluir_prueba:
        q = q.filter(models.ReporteApagon.fuente == "ciudadano")
    return [{
        "id": r.id, "sector": nombre, "inicio": r.inicio, "fin": r.fin, "duracion_h": _duracion_h(r),
        "programado": r.programado, "fuente": r.fuente,
        "infraestructura": {"postes": r.postes_mal_estado, "cables": r.cables_colgando,
                            "transformador": r.transformador_danado, "irregulares": r.conexiones_irregulares},
    } for r, nombre in q.order_by(models.ReporteApagon.inicio.desc()).limit(500).all()]


# ── Datos reales del OC y predicción ──────────────────────────────────────────
@router.post("/sincronizar")
def sincronizar_oc(db: Session = Depends(get_db)):
    """Descarga del Organismo Coordinador los días que falten y limpia la caché."""
    res = predictor_apagones.sincronizar(db)
    cache.borrar_prefijo("apagones:")
    return res


@router.get("/prediccion")
def prediccion(db: Session = Depends(get_db)):
    if (c := cache.leer("apagones:prediccion")) is not None:
        return c
    try:
        res = predictor_apagones.predecir(db)
    except FileNotFoundError as e:
        raise HTTPException(503, str(e))
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    cache.guardar("apagones:prediccion", res, 1800)
    return res


@router.get("/historico")
def historico(dias: int = Query(30, ge=1, le=400), db: Session = Depends(get_db)):
    """MWh no servidos por día y distribuidora (datos reales del OC guardados en la base)."""
    desde = datetime.now() - timedelta(days=dias)
    dia = func.date_trunc("day", models.PotenciaNoServida.momento)
    filas = db.query(
        dia.label("dia"), models.PotenciaNoServida.distribuidora,
        func.sum(models.PotenciaNoServida.mw_total), func.sum(models.PotenciaNoServida.generacion),
        func.sum(models.PotenciaNoServida.mantenimiento), func.sum(models.PotenciaNoServida.transmision),
        func.sum(models.PotenciaNoServida.distribucion),
    ).filter(models.PotenciaNoServida.momento >= desde).group_by(dia, models.PotenciaNoServida.distribuidora
                                                                ).order_by(dia).all()
    return [{"dia": d.date().isoformat(), "distribuidora": dist, "mwh": round(t, 1),
             "generacion": round(g, 1), "mantenimiento": round(m, 1), "transmision": round(tr, 1),
             "distribucion": round(di, 1)} for d, dist, t, g, m, tr, di in filas]


@router.get("/modelo")
def info_modelo():
    """Métricas del modelo con datos reales (evaluación en un periodo que no vio al entrenar)."""
    try:
        _, meta = predictor_apagones.cargar_modelo()
    except FileNotFoundError as e:
        raise HTTPException(503, str(e))
    return meta
