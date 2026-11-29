import json
import urllib.request
import geopandas as gpd
from sqlalchemy import create_engine, text
from io import BytesIO
import urllib.parse
from geoalchemy2 import Geometry

# --- CONFIGURACIÓN ---
# La conexión se lee del archivo .env (ver .env.example), nunca se escribe aquí.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATABASE_URL as DB_URL
GITHUB_API_URL = "https://api.github.com/repos/jeancharlyjs/GEOJSON-RepublicaDominicana/contents/Provincias/geojson"

GITHUB_API_URL = "https://api.github.com/repos/jeancharlyjs/GEOJSON-RepublicaDominicana/contents/Provincias/geojson"

engine = create_engine(DB_URL)

def cargar_provincias_desde_github():
    try:
        print("🔗 Conectando con la API de GitHub...")
        req = urllib.request.Request(GITHUB_API_URL)
        req.add_header('User-Agent', 'Mozilla/5.0')
        
        with urllib.request.urlopen(req) as response:
            archivos = json.loads(response.read().decode())

        primera_vez = True

        for archivo in archivos:
            if archivo['name'].endswith('.geojson'):
                nombre_archivo = archivo['name']
                # CODIFICAMOS LA URL para manejar acentos como la Ó de Dajabón
                # Dividimos la URL para no codificar el 'https://'
                base_url = archivo['download_url'].rsplit('/', 1)[0]
                file_name_encoded = urllib.parse.quote(nombre_archivo)
                download_url = f"{base_url}/{file_name_encoded}"
                
                print(f"⏳ Procesando: {nombre_archivo}")

                req_file = urllib.request.Request(download_url)
                req_file.add_header('User-Agent', 'Mozilla/5.0')

                with urllib.request.urlopen(req_file) as res:
                    data = res.read()
                    gdf = gpd.read_file(BytesIO(data))

                # Estandarizar nombre
                col_nombre = next((c for c in gdf.columns if c.upper() in ['TOPONIMIA', 'PROVINCIA', 'NAM', 'NAME']), None)
                if col_nombre:
                    gdf = gdf.rename(columns={col_nombre: 'nombre'})
                else:
                    gdf['nombre'] = nombre_archivo.replace('.geojson', '')

                # Forzar a MultiPolygon
                gdf['geometry'] = [geom if geom.geom_type == 'MultiPolygon' else gpd.array.MultiPolygon([geom]) for geom in gdf.geometry]
                
                gdf.set_crs(epsg=4326, allow_override=True, inplace=True)

                if primera_vez:
                    gdf[['nombre', 'geometry']].to_postgis(
                        "provincias", 
                        engine, 
                        if_exists='replace', 
                        index=False,
                        dtype={'geometry': Geometry('MULTIPOLYGON', srid=4326)}
                    )
                    primera_vez = False
                else:
                    gdf[['nombre', 'geometry']].to_postgis(
                        "provincias", 
                        engine, 
                        if_exists='append', 
                        index=False,
                        dtype={'geometry': Geometry('MULTIPOLYGON', srid=4326)}
                    )

        print(f"\n✅ ¡Carga completa exitosa!")

    except Exception as e:
        print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    cargar_provincias_desde_github()