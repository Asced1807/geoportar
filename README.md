# Geoportar

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24663131.svg)](https://doi.org/10.5281/zenodo.24663131)

Geoportal eléctrico de la República Dominicana. Lo hice para estudiar los apagones con datos reales y para tener una herramienta que ayude a que no se vaya la luz: ver qué transformadores están al límite, por qué se amplía la red, dónde se pierde la energía y si la factura que llega es justa.

Empezó en 2024 como un formulario de apagones para Santo Domingo Oeste y lo fui convirtiendo en esto.

## Qué tiene

- **Apagones con datos reales.** Descargo del Organismo Coordinador (OC-SENI) la potencia no servida de cada hora, por distribuidora y por causa, desde 2019. Con eso entrené un modelo que predice con un día de antelación en qué horas habrá apagón en EDESUR, EDENORTE y EDEESTE.
- **Red de distribución.** Mapa de transformadores con su carga, sus abonados y sus alertas; ranking de sobrecarga con proyección; y detección de robo de energía comparando lo que entrega cada transformador con lo que se factura.
- **Zonas y ampliaciones.** Un formulario para anotar por qué se amplía un transformador (casa convertida en apartamentos, colmados, farmacia, taller…) y ver qué tipo de crecimiento está obligando a reforzar la red.
- **Factura transparente.** Comparas tu factura con la tarifa oficial de la SIE y con lo que gastan tus aparatos. Te explica por qué el mismo consumo puede salir mucho más caro (desde 701 kWh se cobra todo el consumo al precio más alto) y te deja el reclamo escrito.
- **Reportes de los vecinos.** Cualquiera puede reportar un apagón en su sector sin dar su nombre.

## Qué datos son reales

| Real | Simulado |
|---|---|
| Potencia no servida del OC-SENI (2019–2026) | Transformadores, abonados y lecturas de carga |
| Clima de Open-Meteo (ERA5) | Alertas, robo y sobrecarga que salen de esas lecturas |
| Mapas y red de transmisión de OpenStreetMap | Reportes y ampliaciones marcados como «prueba» |
| Regiones, provincias y municipios | |
| Tarifa BTS-1 de la SIE | |

Las distribuidoras no publican el inventario de su red ni las mediciones de sus transformadores, por eso esa parte va con datos de prueba. Si algún día se consiguen, se cargan y todo funciona igual.

## Cómo lo uso

Necesitas Docker, Python 3.12 con [uv](https://docs.astral.sh/uv/) y Node.js con pnpm.

```bash
cp .env.example .env
uv sync
docker compose up -d                         # PostGIS y Redis

# datos (la primera vez)
python -m etl.oc_potencia_no_servida         # descarga el histórico del OC
python -m etl.clima_open_meteo
python -m ml.entrenar_apagones               # entrena el modelo
python -m scripts.cargar_capas               # regiones, provincias y municipios
python -m scripts.cargar_apagones            # sectores e histórico en la base
python scripts/seed_data.py                  # red de distribución de prueba

python run_web.py                            # abre la aplicación en http://127.0.0.1:4173
```

Para las capas administrativas hay que clonar antes [GEOJSON-RepublicaDominicana](https://github.com/jeancharlyjs/GEOJSON-RepublicaDominicana) en `data/capas_rd/repo`.

También queda la versión vieja en Streamlit: `python run_app.py`.

## Cómo está hecho

- **API:** FastAPI, SQLAlchemy y GeoAlchemy2 sobre PostgreSQL/PostGIS, con Redis de caché.
- **Modelo:** gradient boosting de scikit-learn.
- **Web:** React, Vite, MapLibre GL, AG Grid y Recharts (carpeta `web/`).

## Artículo

Con estos datos escribí el artículo *Apagones en la República Dominicana: evidencia horaria 2019–2026, sobrecarga de la red de distribución y predicción con un día de antelación*. Autor: Elvin Coronado Reyes · ORCID [0009-0006-4396-5728](https://orcid.org/0009-0006-4396-5728). Está publicado en Zenodo: **https://doi.org/10.5281/zenodo.24663131**. El PDF también está en [`docs/articulo/`](docs/articulo/Prediccion_apagones_RD_Coronado_2026.pdf) y el código LaTeX al lado.

Para citarlo:

> Coronado Reyes, E. (2026). *Apagones en la República Dominicana: evidencia horaria 2019–2026, sobrecarga de la red de distribución y predicción con un día de antelación* (v1.0). Zenodo. https://doi.org/10.5281/zenodo.24663131

Algunos resultados:
- El modelo acierta con un AUC-ROC de 0,829 en meses que nunca vio, mejor que mirar solo lo que pasa normalmente a esa hora (0,770).
- Los cortes por sobrecarga de la red de distribución crecieron unas 200 veces entre 2021 y 2024, casi todos de noche y en verano.
- El apagón general del 11 de noviembre de 2025 casi no aparece en el dato oficial.

## Licencia

BSD de 2 cláusulas (licencia FreeBSD). Mira el archivo [LICENSE](LICENSE).

Los datos de OpenStreetMap que uso (`data/osm/`) son © colaboradores de OpenStreetMap, con licencia ODbL.
