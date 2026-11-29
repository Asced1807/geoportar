"""Red de distribución y factura transparente.

  /red/zonas                 carga y saturación de transformadores por sector
  /red/transformadores       lista para formularios
  /red/cambios  (GET/POST)   ampliaciones de transformadores y su motivo
  /red/cambios/resumen       qué tipo de carga está obligando a ampliar
  /red/tarifa                tarifa BTS-1 y catálogo de aparatos
  /red/factura/verificar     revisa una factura (anónima) y genera el reclamo
  /red/factura/resumen       estadísticas agregadas de las facturas revisadas
"""

from collections import Counter
from datetime import datetime, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

import cache
import models
from database import get_db
from ml import tarifa

router = APIRouter(prefix="/red", tags=["Red y factura"])

MOTIVOS = [
    "Casa convertida en apartamentos", "Edificio de apartamentos nuevo", "Más viviendas en la calle",
    "Colmado(s)", "Farmacia", "Microempresa / taller", "Salón de belleza / barbería",
    "Comida / restaurante / repostería", "Iglesia, escuela o centro comunitario",
    "Aires acondicionados nuevos en la zona", "Conexiones irregulares", "Avería por sobrecarga", "Otro",
]


# ── Zonas y transformadores ───────────────────────────────────────────────────
@router.get("/zonas")
def zonas(db: Session = Depends(get_db)):
    """Por sector: kVA instalados, carga pico reciente y % de transformadores saturados."""
    if (c := cache.leer("red:zonas")) is not None:
        return c
    desde = datetime.utcnow() - timedelta(days=30)
    pico = dict(db.query(models.LecturaTransformador.transformador_id,
                         func.max(models.LecturaTransformador.carga_actual_kva))
                .filter(models.LecturaTransformador.timestamp >= desde)
                .group_by(models.LecturaTransformador.transformador_id).all())
    cambios = Counter(t for (t,) in db.query(models.CambioTransformador.transformador_id).all())
    out: dict[str, dict] = {}
    for t in db.query(models.Transformador).all():
        z = out.setdefault(t.sector or "Sin sector", {
            "sector": t.sector or "Sin sector", "distribuidora": t.distribuidora, "transformadores": 0,
            "kva_instalados": 0.0, "kva_pico": 0.0, "saturados": 0, "en_riesgo": 0, "ampliaciones": 0,
            "lat": 0.0, "lon": 0.0})
        p = pico.get(t.id)
        z["transformadores"] += 1
        z["kva_instalados"] += t.capacidad_kva
        z["lat"] += t.latitud; z["lon"] += t.longitud
        z["ampliaciones"] += cambios.get(t.id, 0)
        if p is not None:
            z["kva_pico"] += p
            u = p / t.capacidad_kva
            z["saturados"] += u >= 1.0
            z["en_riesgo"] += 0.8 <= u < 1.0
    res = []
    for z in out.values():
        n = z["transformadores"]
        z["lat"] /= n; z["lon"] /= n
        z["utilizacion_pct"] = round(100 * z["kva_pico"] / z["kva_instalados"], 1) if z["kva_instalados"] else None
        z["kva_instalados"] = round(z["kva_instalados"], 1); z["kva_pico"] = round(z["kva_pico"], 1)
        res.append(z)
    res.sort(key=lambda z: -(z["utilizacion_pct"] or 0))
    cache.guardar("red:zonas", res, 600)
    return res


@router.get("/transformadores")
def transformadores(db: Session = Depends(get_db)):
    return [{"id": t.id, "codigo": t.numero_serie, "sector": t.sector, "kva": t.capacidad_kva,
             "distribuidora": t.distribuidora}
            for t in db.query(models.Transformador).order_by(models.Transformador.sector).all()]


# ── Ampliaciones ──────────────────────────────────────────────────────────────
class CambioIn(BaseModel):
    transformador_id: int
    estado: Literal["SOLICITUD", "REALIZADO"] = "SOLICITUD"
    kva_nuevo: float = Field(gt=0, le=2500)
    motivos: list[str] = Field(min_length=1)
    nuevas_viviendas: int = Field(0, ge=0, le=2000)
    nuevos_negocios: int = Field(0, ge=0, le=500)
    carga_nueva_kw: Optional[float] = Field(None, ge=0, le=5000)
    hubo_averia: bool = False
    registrado_por: Literal["tecnico", "ciudadano"] = "tecnico"
    comentario: Optional[str] = Field(None, max_length=800)


@router.get("/motivos")
def motivos():
    return MOTIVOS


@router.post("/cambios", status_code=201)
def crear_cambio(data: CambioIn, db: Session = Depends(get_db)):
    t = db.get(models.Transformador, data.transformador_id)
    if not t:
        raise HTTPException(404, "Transformador no encontrado")
    malos = [m for m in data.motivos if m not in MOTIVOS]
    if malos:
        raise HTTPException(422, f"Motivos no válidos: {malos}")
    c = models.CambioTransformador(
        transformador_id=t.id, estado=data.estado, kva_antes=t.capacidad_kva, kva_nuevo=data.kva_nuevo,
        motivos=";".join(data.motivos), nuevas_viviendas=data.nuevas_viviendas,
        nuevos_negocios=data.nuevos_negocios, carga_nueva_kw=data.carga_nueva_kw,
        hubo_averia=data.hubo_averia, registrado_por=data.registrado_por, comentario=data.comentario)
    if data.estado == "REALIZADO":
        t.capacidad_kva = data.kva_nuevo
    db.add(c); db.commit()
    cache.borrar_prefijo("red:"); cache.borrar_prefijo("ml:")
    return {"id": c.id, "mensaje": f"Registrado para {t.numero_serie} ({c.kva_antes:g} → {c.kva_nuevo:g} kVA)"}


@router.get("/cambios")
def listar_cambios(db: Session = Depends(get_db)):
    filas = db.query(models.CambioTransformador, models.Transformador).join(
        models.Transformador, models.Transformador.id == models.CambioTransformador.transformador_id
    ).order_by(models.CambioTransformador.fecha.desc()).limit(300).all()
    return [{"id": c.id, "fecha": c.fecha, "transformador": t.numero_serie, "sector": t.sector,
             "estado": c.estado, "kva_antes": c.kva_antes, "kva_nuevo": c.kva_nuevo,
             "motivos": c.motivos.split(";"), "viviendas": c.nuevas_viviendas, "negocios": c.nuevos_negocios,
             "carga_nueva_kw": c.carga_nueva_kw, "averia": c.hubo_averia, "por": c.registrado_por}
            for c, t in filas]


@router.get("/cambios/resumen")
def resumen_cambios(db: Session = Depends(get_db)):
    cont, kva = Counter(), Counter()
    for c in db.query(models.CambioTransformador).all():
        for m in c.motivos.split(";"):
            cont[m] += 1
            kva[m] += max(0.0, c.kva_nuevo - c.kva_antes)
    return [{"motivo": m, "casos": n, "kva_agregados": round(kva[m], 1)} for m, n in cont.most_common()]


# ── Factura transparente ──────────────────────────────────────────────────────
@router.get("/tarifa")
def ver_tarifa():
    return {"fuente": tarifa.FUENTE_TARIFA, "tarifas": tarifa.TARIFAS, "aparatos": tarifa.APARATOS}


class AparatoIn(BaseModel):
    aparato: str
    cantidad: int = Field(1, ge=0, le=50)
    horas: Optional[float] = Field(None, ge=0, le=24)


class FacturaIn(BaseModel):
    distribuidora: Literal["EDESUR", "EDENORTE", "EDEESTE"]
    sector: Optional[str] = Field(None, max_length=120)
    dias: int = Field(30, ge=1, le=120)
    kwh: float = Field(ge=0, le=100000)
    monto: float = Field(ge=0, le=10_000_000)
    lectura: Literal["real", "estimada", "real_tras_estimada", "no_se"] = "no_se"
    kwh_anterior: Optional[float] = Field(None, ge=0)
    monto_anterior: Optional[float] = Field(None, ge=0)
    aparatos: list[AparatoIn] = []
    guardar: bool = True


@router.post("/factura/verificar")
def verificar_factura(data: FacturaIn, db: Session = Depends(get_db)):
    aps = [{k: v for k, v in a.model_dump().items() if v is not None} for a in data.aparatos]
    res = tarifa.verificar(data.distribuidora, data.dias, data.kwh, data.monto, data.lectura,
                           data.kwh_anterior, data.monto_anterior, aps or None)
    if data.guardar:
        db.add(models.VerificacionFactura(
            distribuidora=data.distribuidora, sector=data.sector, dias=data.dias, kwh=data.kwh,
            monto=data.monto, monto_tarifa=res["monto_tarifa"],
            kwh_aparatos=(res["consumo_aparatos"] or {}).get("kwh"), lectura=data.lectura,
            reclamar=res["reclamar"], hallazgos=";".join(h["titulo"] for h in res["hallazgos"])))
        db.commit()
    return res


@router.get("/factura/resumen")
def resumen_facturas(db: Session = Depends(get_db)):
    filas = db.query(models.VerificacionFactura).all()
    if not filas:
        return {"total": 0}
    cont = Counter(h for f in filas for h in (f.hallazgos or "").split(";") if h)
    return {
        "total": len(filas), "con_reclamo": sum(f.reclamar for f in filas),
        "sobrecobro_total_rd": round(sum(max(0, f.monto - f.monto_tarifa) for f in filas), 2),
        "hallazgos": [{"hallazgo": h, "casos": n} for h, n in cont.most_common()],
        "por_distribuidora": dict(Counter(f.distribuidora for f in filas)),
    }


# ── Red eléctrica real (OpenStreetMap) ────────────────────────────────────────
_OSM = __import__("pathlib").Path(__file__).resolve().parent.parent / "data" / "osm" / "infra_electrica_sdo.json"


@router.get("/infra-osm")
def infra_osm():
    """Líneas, torres y subestaciones mapeadas en OpenStreetMap, como GeoJSON."""
    if (c := cache.leer("red:infra-osm")) is not None:
        return c
    import json as _json
    feats = []
    if _OSM.exists():
        for e in _json.loads(_OSM.read_text()).get("elements", []):
            tags = e.get("tags", {})
            tipo = tags.get("power")
            props = {"tipo": tipo, "nombre": tags.get("name"), "voltaje": tags.get("voltage"),
                     "operador": tags.get("operator")}
            if e["type"] == "way" and "geometry" in e:
                coords = [[g["lon"], g["lat"]] for g in e["geometry"]]
                if tipo == "substation" and len(coords) >= 4 and coords[0] == coords[-1]:
                    geom = {"type": "Polygon", "coordinates": [coords]}
                else:
                    geom = {"type": "LineString", "coordinates": coords}
            elif e["type"] == "node":
                geom = {"type": "Point", "coordinates": [e["lon"], e["lat"]]}
            else:
                continue
            feats.append({"type": "Feature", "geometry": geom, "properties": props})
    res = {"type": "FeatureCollection", "features": feats,
           "atribucion": "© colaboradores de OpenStreetMap (ODbL)"}
    cache.guardar("red:infra-osm", res, 86400)
    return res
