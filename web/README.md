# Geoportar · interfaz web

Interfaz de Geoportar hecha con React, MapLibre GL, AG Grid y Recharts. Usa la misma API de FastAPI (PostGIS + Redis) que la versión de Streamlit.

## Arrancar

Desde la carpeta del proyecto:

```bash
python run_web.py          # compila y abre http://127.0.0.1:4173
python run_web.py --dev    # modo desarrollo en http://127.0.0.1:5173
```

O a mano: `docker compose up -d`, después `uvicorn main:app --port 8000` y por último `cd web && pnpm dev`.

## Páginas

| Página | Qué muestra |
|---|---|
| Panel | Riesgo de apagón de hoy por distribuidora, estado de la red y últimas alertas |
| Mapa de la red | Transformadores sobre el mapa real, con su carga, abonados y alertas (clic en un punto) |
| Apagones | Predicción hora a hora, sectores con reportes, energía no servida por causa y formulario de reporte |
| Alertas | Sobrecargas y sospechas de robo; se marcan como resueltas |
| Sobrecarga | Ranking de transformadores y proyección de carga |
| Robo de energía | Balance de energía entregada frente a la facturada por transformador |
| Zonas y ampliaciones | Saturación por sector y formulario de por qué se amplía cada transformador |
| Factura transparente | Verificador de facturas con la tarifa oficial y reclamo listo |
| Modelo y datos | Qué es real, qué es simulado y cómo se evaluó el modelo |

Mapas base: OpenStreetMap (calles y modo oscuro) y Esri (satélite). Las capas de referencia son las regiones, provincias y municipios del geoportal y la red de transmisión de OpenStreetMap.
