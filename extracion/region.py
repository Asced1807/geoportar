import json
import urllib.request
import urllib.parse
import geopandas as gpd
from sqlalchemy import create_engine
from io import BytesIO
from geoalchemy2 import Geometry
from shapely.geometry import MultiPolygon, Polygon  # <-- Importación necesaria

# --- CONFIGURACIÓN ---
# La conexión se lee del archivo .env (ver .env.example), nunca se escribe aquí.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATABASE_URL as DB_URL
engine = create_engine(DB_URL)

GITHUB_API_URL = "https://api.github.com/repos/jeancharlyjs/GEOJSON-RepublicaDominicana/contents/Region/geojson"

def cargar_regiones():
    try:
        print(f"🔗 Conectando a la carpeta de Regiones en GitHub...")
        req = urllib.request.Request(GITHUB_API_URL)
        req.add_header('User-Agent', 'Mozilla/5.0')
        
        with urllib.request.urlopen(req) as response:
            archivos = json.loads(response.read().decode())

        primera_vez = True

        for archivo in archivos:
            if archivo['name'].endswith('.geojson'):
                nombre_archivo = archivo['name']
                base_url = archivo['download_url'].rsplit('/', 1)[0]
                download_url = f"{base_url}/{urllib.parse.quote(nombre_archivo)}"
                
                print(f"⏳ Procesando Región: {nombre_archivo}")

                req_file = urllib.request.Request(download_url)
                req_file.add_header('User-Agent', 'Mozilla/5.0')

                with urllib.request.urlopen(req_file) as res:
                    gdf = gpd.read_file(BytesIO(res.read()))

                # Estandarizar nombre
                gdf['nombre'] = nombre_archivo.replace('.geojson', '')

                # --- CORRECCIÓN DE MULTIPOLYGON ---
                # Esta lógica asegura que si es Polygon se convierta a MultiPolygon usando Shapely
                gdf['geometry'] = gdf['geometry'].apply(
                    lambda x: MultiPolygon([x]) if isinstance(x, Polygon) else x
                )
                
                gdf.set_crs(epsg=4326, allow_override=True, inplace=True)

                modo = 'replace' if primera_vez else 'append'
                
                gdf[['nombre', 'geometry']].to_postgis(
                    "regiones", 
                    engine, 
                    if_exists=modo, 
                    index=False,
                    dtype={'geometry': Geometry('MULTIPOLYGON', srid=4326)}
                )
                primera_vez = False

        print(f"\n✅ ¡Carga de Regiones finalizada con éxito!")

    except Exception as e:
        print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    cargar_regiones()