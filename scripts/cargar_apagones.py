"""Prepara la base de datos para el módulo de apagones.

  1. Crea las tablas nuevas (sectores, reportes_apagon, potencia_no_servida).
  2. Carga los 12 sectores de Santo Domingo Oeste (zona de concesión de EDESUR).
  3. Carga el histórico REAL de potencia no servida del OC (data/oc/potencia_no_servida.csv).
  4. Opcional (--reportes-prueba N): crea N reportes ciudadanos de PRUEBA, marcados con
     fuente='prueba', solo para ver la interfaz funcionando. No se usan para entrenar.

Uso:
    python -m scripts.cargar_apagones [--dias-historico 400] [--reportes-prueba 60]
"""

import argparse
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from geoalchemy2.shape import from_shape
from shapely.geometry import MultiPolygon, shape
from sqlalchemy import text

import models
from database import Base, SessionLocal, engine
from ml import apagones_dataset as ds

RAIZ = Path(__file__).resolve().parent.parent
GEOJSON = RAIZ / "data" / "sectores" / "santo_domingo_oeste.geojson"


def cargar_sectores(db) -> int:
    datos = json.loads(GEOJSON.read_text(encoding="utf-8"))
    n = 0
    for f in datos["features"]:
        nombre = f["properties"]["name"]
        if db.query(models.Sector).filter_by(nombre=nombre).first():
            continue
        geom = shape(f["geometry"])
        if geom.geom_type == "Polygon":
            geom = MultiPolygon([geom])
        db.add(models.Sector(nombre=nombre, municipio="Santo Domingo Oeste", distribuidora="EDESUR",
                             geometry=from_shape(geom, srid=4326)))
        n += 1
    db.commit()
    return n


def cargar_historico(db, dias: int) -> int:
    pns = ds.cargar_pns()
    desde = pns["momento"].max() - timedelta(days=dias)
    pns = pns[pns["momento"] > desde]
    db.execute(text("DELETE FROM potencia_no_servida WHERE momento > :d"), {"d": desde.to_pydatetime()})
    filas = [{
        "momento": r.momento.to_pydatetime(), "distribuidora": r.distribuidora, "mw_total": float(r.mw_total),
        **{f: float(getattr(r, f)) for f in ds.FAMILIAS},
    } for r in pns.itertuples()]
    db.bulk_insert_mappings(models.PotenciaNoServida, filas)
    db.commit()
    return len(filas)


def reportes_prueba(db, n: int) -> int:
    sectores = db.query(models.Sector).all()
    rng = random.Random(7)
    for _ in range(n):
        s = rng.choice(sectores)
        inicio = datetime.now() - timedelta(days=rng.uniform(0, 30), hours=rng.uniform(0, 24))
        db.add(models.ReporteApagon(
            sector_id=s.id, inicio=inicio, fin=inicio + timedelta(hours=rng.uniform(0.5, 6)),
            programado=rng.random() < 0.3, postes_mal_estado=rng.random() < 0.2,
            cables_colgando=rng.random() < 0.2, transformador_danado=rng.random() < 0.1,
            conexiones_irregulares=rng.random() < 0.15, fuente="prueba",
            comentario="DATO DE PRUEBA (no real)",
        ))
    db.commit()
    return n


def ampliaciones_prueba(db, n: int) -> int:
    """Ampliaciones de PRUEBA (registrado_por='prueba') para ver el formulario y el resumen funcionando."""
    from routers.red import MOTIVOS
    trafos = db.query(models.Transformador).all()
    if not trafos:
        return 0
    rng = random.Random(11)
    pesos = [6, 3, 4, 5, 2, 3, 2, 2, 1, 4, 2, 3, 1]
    for _ in range(n):
        t = rng.choice(trafos)
        mot = list({m for m in rng.choices(MOTIVOS, weights=pesos, k=rng.randint(1, 3))})
        db.add(models.CambioTransformador(
            transformador_id=t.id, estado=rng.choice(["SOLICITUD", "REALIZADO"]), kva_antes=t.capacidad_kva,
            kva_nuevo=t.capacidad_kva * rng.choice([1.5, 2, 2]), motivos=";".join(mot),
            nuevas_viviendas=rng.randint(0, 12), nuevos_negocios=rng.randint(0, 4),
            hubo_averia=rng.random() < 0.4, registrado_por="prueba", comentario="DATO DE PRUEBA (no real)",
            fecha=datetime.now() - timedelta(days=rng.uniform(0, 180))))
    db.commit()
    return n


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dias-historico", type=int, default=400)
    p.add_argument("--reportes-prueba", type=int, default=0)
    p.add_argument("--ampliaciones-prueba", type=int, default=0)
    args = p.parse_args()

    with engine.begin() as con:
        con.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        print("Sectores nuevos:", cargar_sectores(db))
        print("Horas de histórico real cargadas:", cargar_historico(db, args.dias_historico))
        if args.reportes_prueba:
            print("Reportes de PRUEBA creados:", reportes_prueba(db, args.reportes_prueba))
        if args.ampliaciones_prueba:
            print("Ampliaciones de PRUEBA creadas:", ampliaciones_prueba(db, args.ampliaciones_prueba))
    finally:
        db.close()


if __name__ == "__main__":
    main()
