import urllib.request
import urllib.parse
import geopandas as gpd
from sqlalchemy import create_engine
from io import BytesIO
from geoalchemy2 import Geometry
from shapely.geometry import MultiPolygon, Polygon

# --- CONFIGURACIÓN ---
# La conexión se lee del archivo .env (ver .env.example), nunca se escribe aquí.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATABASE_URL as DB_URL
engine = create_engine(DB_URL)

URL_MUNICIPIO_RAW = "https://github.com/jeancharlyjs/GEOJSON-RepublicaDominicana/raw/main/Municipio/Municipio.geojson"

def cargar_municipios_completo():
    try:
        print(f"🔗 Descargando archivo maestro de Municipios...")
        req = urllib.request.Request(URL_MUNICIPIO_RAW)
        req.add_header('User-Agent', 'Mozilla/5.0')
        
        with urllib.request.urlopen(req) as res:
            gdf = gpd.read_file(BytesIO(res.read()))

        # Mapeo según los datos que detectamos en tu ejecución anterior
        # Renombramos NOMBRE a nombre y PROVINCIA a provincia_nombre para mayor claridad
        gdf = gdf.rename(columns={'NOMBRE': 'nombre', 'PROVINCIA': 'provincia_nombre'})

        # Forzar a MultiPolygon
        gdf['geometry'] = gdf['geometry'].apply(
            lambda x: MultiPolygon([x]) if isinstance(x, Polygon) else x
        )
        
        gdf.set_crs(epsg=4326, allow_override=True, inplace=True)

        print("🚀 Intentando conectar y subir datos a 'municipios'...")
        
        # Ahora guardamos: nombre, provincia_nombre y geometry
        # Esto te servirá mucho para hacer filtros luego
        gdf[['nombre', 'provincia_nombre', 'geometry']].to_postgis(
            "municipios", 
            engine, 
            if_exists='replace', 
            index=False,
            dtype={'geometry': Geometry('MULTIPOLYGON', srid=4326)}
        )

        print(f"\n✅ ¡Éxito! {len(gdf)} municipios cargados correctamente.")

    except Exception as e:
        print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    cargar_municipios_completo()