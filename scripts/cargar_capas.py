"""Carga las capas del geoportal (regiones, provincias, municipios) en la base de datos.

Fuente: github.com/jeancharlyjs/GEOJSON-RepublicaDominicana (la misma que usaban los scripts
de extracion/), clonado en data/capas_rd/repo. A diferencia de aquellos scripts, no reemplaza
las tablas (to_postgis 'replace' borraba la clave primaria): inserta con el ORM y enlaza
municipio → provincia → región por nombre.

Uso:
    git clone --depth 1 https://github.com/jeancharlyjs/GEOJSON-RepublicaDominicana.git data/capas_rd/repo
    python -m scripts.cargar_capas
"""

import unicodedata
from pathlib import Path

import geopandas as gpd
from geoalchemy2.shape import from_shape
from shapely.geometry import MultiPolygon, Polygon
from sqlalchemy import text

import models
from database import Base, SessionLocal, engine

REPO = Path(__file__).resolve().parent.parent / "data" / "capas_rd" / "repo"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper().strip()
    return " ".join(s.split())


def multi(g):
    g = g.buffer(0) if not g.is_valid else g
    return MultiPolygon([g]) if isinstance(g, Polygon) else g


def leer(path: Path) -> gpd.GeoDataFrame:
    gdf = gpd.read_file(path)
    if gdf.crs is not None and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(4326)
    return gdf


def main() -> None:
    with engine.begin() as con:
        con.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        db.execute(text("TRUNCATE municipios, provincias, regiones RESTART IDENTITY CASCADE"))

        regiones = {}
        for f in sorted((REPO / "Region" / "geojson").glob("*.geojson")):
            gdf = leer(f)
            r = models.Region(nombre=f.stem.title(),
                              geometry=from_shape(multi(gdf.geometry.union_all()), srid=4326))
            db.add(r); db.flush()
            regiones[r.id] = r
        print("Regiones:", len(regiones))

        provincias = {}
        for f in sorted((REPO / "Provincias" / "geojson").glob("*.geojson")):
            gdf = leer(f)
            geom = multi(gdf.geometry.union_all())
            centro = geom.representative_point()
            region_id = next((rid for rid, r in regiones.items()
                              if from_shape_contains(r, centro)), None)
            p = models.Provincia(nombre=f.stem.title(), region_id=region_id,
                                 geometry=from_shape(geom, srid=4326))
            db.add(p); db.flush()
            provincias[norm(f.stem)] = p.id
        print("Provincias:", len(provincias))

        mun = leer(REPO / "Municipio" / "Municipio.geojson")
        col_nom = next(c for c in mun.columns if c.upper() in ("NOMBRE", "TOPONIMIA", "NAME"))
        col_prov = next((c for c in mun.columns if c.upper() == "PROVINCIA"), None)
        n = 0
        for _, row in mun.iterrows():
            if row.geometry is None:
                continue
            pnom = row[col_prov] if col_prov else None
            db.add(models.Municipio(
                nombre=str(row[col_nom]).title(), provincia_nombre=str(pnom).title() if pnom else None,
                provincia_id=provincias.get(norm(pnom)) if pnom else None,
                geometry=from_shape(multi(row.geometry), srid=4326)))
            n += 1
        db.commit()
        print("Municipios:", n)
    finally:
        db.close()


def from_shape_contains(region: models.Region, punto) -> bool:
    from geoalchemy2.shape import to_shape
    return to_shape(region.geometry).contains(punto)


if __name__ == "__main__":
    main()
