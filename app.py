import json
from pathlib import Path
import streamlit as st
import requests
import folium
from folium.plugins import HeatMap
from streamlit_folium import st_folium
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

st.set_page_config(
    page_title="Geoportal Eléctrico RD",
    layout="wide",
    page_icon="⚡",
    initial_sidebar_state="expanded",
)

from config import API_URL

COLORES_NIVEL = {
    "ALTO":        "#e74c3c",
    "MEDIO":       "#e67e22",
    "BAJO":        "#f1c40f",
    "NORMAL":      "#2ecc71",
    "SIN_DATOS":   "#95a5a6",
    "CRITICO":     "#e74c3c",
    "ADVERTENCIA": "#e67e22",
    "ROBO":        "#8e44ad",
    "SOBRECARGA":  "#e74c3c",
    "FALLA":       "#e67e22",
}

# ── Helpers de API ─────────────────────────────────────────────────────────────
# ── Mapas reales: calles de OpenStreetMap + satélite + infraestructura eléctrica mapeada ──
_OSM_INFRA = Path(__file__).resolve().parent / "data" / "osm" / "infra_electrica_sdo.json"


_ESTILO_CAPA = {"regiones": ("#1f618d", 2.5), "provincias": ("#336699", 1.5), "municipios": ("#5d6d7e", 1)}


def mapa_real(location, zoom: int, mostrar: tuple[str, ...] = ()) -> folium.Map:
    """Mapa con calles reales (OpenStreetMap), satélite (Esri), las capas del geoportal
    (regiones, provincias, municipios) y la red de transmisión real de OpenStreetMap."""
    m = folium.Map(location=location, zoom_start=zoom, tiles=None, control_scale=True)
    folium.TileLayer("OpenStreetMap", name="Calles (OpenStreetMap)").add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri, Maxar, Earthstar Geographics", name="Satélite (Esri)").add_to(m)
    for capa, (color, peso) in _ESTILO_CAPA.items():
        if capa not in mostrar:  # solo las capas pedidas: cada una pesa cientos de KB en el navegador
            continue
        geo = api_get(f"/mapa/{capa}")
        if geo and geo.get("features"):
            folium.GeoJson(
                geo, name=f"Capa: {capa.capitalize()}",
                style_function=lambda _f, c=color, w=peso: {"fillColor": c, "color": c, "weight": w,
                                                             "fillOpacity": 0.04},
                tooltip=folium.GeoJsonTooltip(fields=["nombre"], aliases=[capa[:-1].capitalize() + ":"]),
            ).add_to(m)
    if _OSM_INFRA.exists():
        capa = folium.FeatureGroup(name="Red eléctrica real (OSM)", show=True)
        for e in json.loads(_OSM_INFRA.read_text()).get("elements", []):
            t = e.get("tags", {}).get("power")
            if e["type"] == "way" and "geometry" in e:
                pts = [[g["lat"], g["lon"]] for g in e["geometry"]]
                if t in ("line", "minor_line", "cable"):
                    folium.PolyLine(pts, color="#c0392b", weight=2, opacity=0.8,
                                    tooltip=f"Línea {e['tags'].get('voltage', '')} V".strip()).add_to(capa)
                elif t == "substation":
                    folium.Polygon(pts, color="#6c3483", fill=True, fill_opacity=0.6,
                                   tooltip=f"Subestación {e['tags'].get('name', '')}".strip()).add_to(capa)
        capa.add_to(m)
    return m


def cerrar_mapa(m: folium.Map) -> folium.Map:
    folium.LayerControl(collapsed=True).add_to(m)
    return m


@st.cache_data(ttl=30, show_spinner=False)
def api_get(path: str):
    try:
        r = requests.get(f"{API_URL}{path}", timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"Error de conexión con API: {e}")
        return None


def api_post(path: str):
    try:
        r = requests.post(f"{API_URL}{path}", timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"Error: {e}")
        return None


# ── Popup HTML para marcadores ─────────────────────────────────────────────────
def popup_transformador(t: dict) -> str:
    colores = {"CRITICO": "#e74c3c", "ADVERTENCIA": "#e67e22", "NORMAL": "#2ecc71", "SIN_DATOS": "#95a5a6"}
    bg = colores.get(t["estado_carga"], "#95a5a6")
    barra_pct = min(t["carga_pct"], 110)
    barra_color = bg
    ultima = t.get("ultima_lectura", "")
    if ultima:
        ultima = ultima[:16].replace("T", " ")
    return f"""
    <div style="width:230px;font-family:Arial,sans-serif;font-size:12px;line-height:1.6;">
      <div style="background:{bg};color:white;padding:6px 10px;border-radius:6px 6px 0 0;
                  font-weight:bold;font-size:13px;">{t['nombre']}</div>
      <div style="padding:8px 10px;background:#fafafa;border:1px solid #eee;border-top:none;border-radius:0 0 6px 6px;">
        <b>Distribuidora:</b> {t['distribuidora']}<br>
        <b>Sector:</b> {t.get('sector') or 'N/D'}<br>
        <b>Capacidad:</b> {t['capacidad_kva']} kVA<br>
        <b>Carga actual:</b> {t['carga_actual_kva']:.1f} kVA
        <div style="background:#eee;border-radius:4px;height:8px;margin:4px 0;">
          <div style="background:{barra_color};width:{barra_pct}%;height:8px;border-radius:4px;"></div>
        </div>
        <b style="color:{bg};">{t['carga_pct']:.1f}% de capacidad</b><br>
        <b>Usuarios activos:</b> {t['usuarios_activos']}<br>
        <b>Alertas activas:</b> {t['alertas_activas']}<br>
        <small style="color:#888;">Última lectura: {ultima or 'Sin datos'}</small>
      </div>
    </div>"""


# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("Geoportal Eléctrico RD")
    st.caption("Monitoreo de transformadores, detección de robo y predicción de sobrecarga.")
    st.divider()

    # ── Modo de visualización del mapa ─────────────────────────────────────────
    st.markdown("**Modo del mapa**")
    modo_mapa = st.radio(
        "modo_selector",
        ["Vista Detallada", "Mapa de Calor"],
        label_visibility="collapsed",
        help="Vista Detallada: cada transformador con su carga, consumo y alertas (clic en el punto).",
    )
    st.divider()

    # ── Filtro distribuidora (aplica a ambos modos) ───────────────────────────
    filtro_dist = st.selectbox(
        "Distribuidora",
        ["Todas", "EDESUR", "ESTE", "EDENORTE"],
    )

    if modo_mapa == "Mapa de Calor":
        st.divider()
        st.markdown("**Intensidad del calor por**")
        var_calor = st.selectbox(
            "var_calor",
            ["Carga actual (kVA)", "% de Capacidad", "Alertas activas"],
            label_visibility="collapsed",
        )
        st.markdown("**Superponer limite administrativo**")
        limite_admin = st.selectbox(
            "limite",
            ["Ninguno", "Regiones", "Provincias"],
            label_visibility="collapsed",
        )
    else:
        st.divider()
        st.markdown("**Capas administrativas**")
        capas_geo = st.multiselect(
            "capas",
            ["Regiones", "Provincias", "Municipios"],
            default=[],
            label_visibility="collapsed",
        )

    st.divider()
    if st.button("Refrescar datos"):
        st.cache_data.clear()
        st.rerun()

# ── Tabs ───────────────────────────────────────────────────────────────────────
st.markdown("""<style>
div[data-baseweb="tab-list"] { gap: 6px; flex-wrap: wrap; }
button[data-baseweb="tab"] { background: #1c1f26; border: 1px solid #3a3f4b; border-bottom: none;
                             border-radius: 8px 8px 0 0; padding: 8px 14px; }
button[data-baseweb="tab"] p { font-size: 1.02rem; font-weight: 600; color: #e8e8e8; }
button[data-baseweb="tab"]:hover { background: #2a2f3a; }
button[data-baseweb="tab"][aria-selected="true"] { background: #000000; border-color: #ff4b4b; }
button[data-baseweb="tab"][aria-selected="true"] p { color: #ff7b5c; }
</style>""", unsafe_allow_html=True)

tab_mapa, tab_alertas, tab_robo, tab_sobrecarga, tab_zonas, tab_factura, tab_apagones = st.tabs([
    "🗺️ Transformadores",
    "🚨 Alertas",
    "🕵️ Robo de energía",
    "📈 Sobrecarga",
    "🏘️ Zonas y Ampliaciones",
    "🧾 Factura Transparente",
    "⚡ Apagones",
])


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — MAPA DE RED
# ══════════════════════════════════════════════════════════════════════════════
with tab_mapa:
    path_trans = "/transformadores/mapa"
    if filtro_dist != "Todas":
        path_trans += f"?distribuidora={filtro_dist}"

    transformadores = api_get(path_trans)

    if transformadores is None:
        st.warning("No se pudo conectar con la API. Verifica que el servidor esté activo en el puerto 8000.")
        st.stop()

    # KPIs
    kpis = api_get("/kpis") or {}
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total", kpis.get("total_transformadores", "–"))
    c2.metric("Criticos", kpis.get("criticos", "–"), delta_color="inverse")
    c3.metric("Advertencias", kpis.get("advertencias", "–"), delta_color="off")
    c4.metric("Normales", kpis.get("normales", "–"))
    c5.metric("Alertas activas", kpis.get("alertas_activas", "–"), delta_color="inverse")

    st.divider()

    m = mapa_real([18.8, -70.2], 8)

    # ── MODO MAPA DE CALOR ────────────────────────────────────────────────────
    if modo_mapa == "Mapa de Calor":

        # Superponer límite administrativo (referencia geográfica)
        if limite_admin != "Ninguno":
            capa_key = {"Regiones": "regiones", "Provincias": "provincias"}[limite_admin]
            geo = api_get(f"/mapa/{capa_key}")
            if geo:
                folium.GeoJson(
                    geo,
                    name=limite_admin,
                    style_function=lambda x: {
                        "fillColor": "transparent",
                        "color": "#555555",
                        "weight": 1.5,
                        "fillOpacity": 0,
                    },
                    tooltip=folium.GeoJsonTooltip(fields=["nombre"], aliases=[f"{limite_admin[:-1]}:"]),
                ).add_to(m)

        # Construir datos del heatmap según la variable elegida
        var_key = {
            "Carga actual (kVA)":  "carga_actual_kva",
            "% de Capacidad":      "carga_pct",
            "Alertas activas":     "alertas_activas",
        }.get(var_calor, "carga_actual_kva")

        heat_data = [
            [t["lat"], t["lon"], float(t.get(var_key, 0) or 0)]
            for t in transformadores
            if t.get("lat") and t.get("lon")
        ]

        if heat_data:
            max_val = max(p[2] for p in heat_data) or 1
            heat_norm = [[p[0], p[1], p[2] / max_val] for p in heat_data]
            HeatMap(
                heat_norm,
                radius=45,
                blur=30,
                min_opacity=0.35,
                max_zoom=13,
                gradient={0.2: "#3498db", 0.5: "#2ecc71", 0.75: "#f39c12", 1.0: "#e74c3c"},
            ).add_to(m)

        # Leyenda del mapa de calor
        leyenda_calor = f"""
        <div style="position:fixed;bottom:40px;left:40px;z-index:9999;
                    background:#ffffff;color:#111111;
                    padding:12px 16px;border-radius:8px;border:1px solid #bbb;
                    font-family:Arial,sans-serif;font-size:12px;
                    box-shadow:2px 2px 8px rgba(0,0,0,.25);min-width:180px;">
          <b style="color:#111111;">Mapa de Calor</b><br>
          <span style="color:#888;font-size:11px;">{var_calor}</span><br><br>
          <div style="display:flex;align-items:center;gap:6px;">
            <div style="width:120px;height:10px;border-radius:4px;
                        background:linear-gradient(to right,#3498db,#2ecc71,#f39c12,#e74c3c);"></div>
          </div>
          <div style="display:flex;justify-content:space-between;font-size:10px;color:#444;margin-top:2px;">
            <span>Bajo</span><span>Alto</span>
          </div><br>
          <span style="color:#333;font-size:11px;">Distribuidora: <b>{filtro_dist}</b></span>
        </div>"""
        m.get_root().html.add_child(folium.Element(leyenda_calor))

    # ── MODO VISTA DETALLADA ──────────────────────────────────────────────────
    else:
        # Capas administrativas de referencia
        for capa in capas_geo:
            capa_key = {"Regiones": "regiones", "Provincias": "provincias"}.get(capa, capa.lower())
            geo = api_get(f"/mapa/{capa_key}")
            if geo:
                folium.GeoJson(
                    geo,
                    name=capa,
                    style_function=lambda x: {
                        "fillColor": "#00aeef",
                        "color": "#336699",
                        "weight": 1,
                        "fillOpacity": 0.07,
                    },
                    tooltip=folium.GeoJsonTooltip(fields=["nombre"], aliases=["Nombre:"]),
                ).add_to(m)

        # Marcadores individuales de transformadores
        color_map = {"red": "#e74c3c", "orange": "#e67e22", "green": "#2ecc71", "gray": "#95a5a6"}
        for t in transformadores:
            fc = color_map.get(t["color"], "#95a5a6")
            folium.CircleMarker(
                location=[t["lat"], t["lon"]],
                radius=9 if t["color"] == "red" else 7,
                color="#333",
                weight=1,
                fill=True,
                fill_color=fc,
                fill_opacity=0.9,
                popup=folium.Popup(popup_transformador(t), max_width=240),
                tooltip=f"{t['nombre']} — {t['carga_pct']:.0f}%",
            ).add_to(m)

        # Leyenda de colores
        leyenda_html = """
        <div style="position:fixed;bottom:40px;left:40px;z-index:9999;
                    background:#ffffff;color:#111111;
                    padding:12px 16px;border-radius:8px;border:1px solid #bbb;
                    font-family:Arial,sans-serif;font-size:13px;
                    box-shadow:2px 2px 8px rgba(0,0,0,.25);">
          <b style="color:#111111;">Estado del transformador</b><br><br>
          <span style="color:#2ecc71;font-size:16px;">&#9679;</span>
          <span style="color:#111111;"> Normal (&lt; 70%)</span><br>
          <span style="color:#e67e22;font-size:16px;">&#9679;</span>
          <span style="color:#111111;"> Advertencia (70-90%)</span><br>
          <span style="color:#e74c3c;font-size:16px;">&#9679;</span>
          <span style="color:#111111;"> Critico (&gt; 90%)</span><br>
          <span style="color:#95a5a6;font-size:16px;">&#9679;</span>
          <span style="color:#111111;"> Sin datos</span>
        </div>"""
        m.get_root().html.add_child(folium.Element(leyenda_html))

    st_folium(m, width="100%", height=620, key=f"mapa_{modo_mapa}_{filtro_dist}")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — PANEL DE ALERTAS
# ══════════════════════════════════════════════════════════════════════════════
with tab_alertas:
    alertas = api_get("/alertas?solo_activas=true") or []

    if not alertas:
        st.success("No hay alertas activas en este momento.")
    else:
        a1, a2, a3 = st.columns(3)
        sobrecarga_n = sum(1 for a in alertas if a["tipo"] == "SOBRECARGA")
        robo_n = sum(1 for a in alertas if a["tipo"] == "ROBO")
        criticos_n = sum(1 for a in alertas if a["nivel"] == "CRITICO")

        a1.metric("Total alertas activas", len(alertas))
        a2.metric("Sobrecargas", sobrecarga_n)
        a3.metric("Sospechas de robo", robo_n)

        st.divider()

        df = pd.DataFrame(alertas)
        df["timestamp"] = pd.to_datetime(df["timestamp"]).dt.strftime("%Y-%m-%d %H:%M")

        col_izq, col_der = st.container(), st.container()  # tabla a todo el ancho y gráfico debajo

        with col_izq:
            st.subheader("Alertas activas")

            df_show = df.copy()
            df_show = df_show.rename(columns={
                "transformador_nombre": "Transformador",
                "distribuidora": "Distribuidora",
                "sector": "Sector",
                "tipo": "Tipo",
                "nivel": "Nivel",
                "descripcion": "Descripcion",
                "timestamp": "Fecha/Hora",
            })
            cols_show = ["Transformador", "Distribuidora", "Sector", "Tipo", "Nivel", "Descripcion", "Fecha/Hora"]
            cols_show = [c for c in cols_show if c in df_show.columns]
            st.dataframe(
                df_show[cols_show],
                use_container_width=True,
                height=420, hide_index=True,
                column_config={
                    "Nivel": st.column_config.TextColumn("Nivel", width="small"),
                    "Tipo":  st.column_config.TextColumn("Tipo",  width="small"),
                },
            )

        with col_der:
            st.subheader("Alertas por distribuidora")
            if "distribuidora" in df.columns:
                fig_bar = px.bar(
                    df.groupby(["distribuidora", "tipo"]).size().reset_index(name="count"),
                    x="distribuidora",
                    y="count",
                    color="tipo",
                    color_discrete_map={"SOBRECARGA": "#e74c3c", "ROBO": "#8e44ad", "FALLA": "#e67e22"},
                    title="Alertas por distribuidora",
                )
                fig_bar.update_layout(margin=dict(t=40, b=0), height=200)
                st.plotly_chart(fig_bar, use_container_width=True)

            st.subheader("Distribución por nivel")
            fig_pie = px.pie(
                df,
                names="nivel",
                color="nivel",
                color_discrete_map={"CRITICO": "#e74c3c", "ADVERTENCIA": "#e67e22"},
                hole=0.4,
            )
            fig_pie.update_layout(margin=dict(t=20, b=0), height=200)
            st.plotly_chart(fig_pie, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — DETECCIÓN DE ROBO
# ══════════════════════════════════════════════════════════════════════════════
with tab_robo:
    st.subheader("Análisis de robo de energía — IsolationForest + Diferencia declarada/real")
    st.caption(
        "El modelo combina (70%) la brecha entre el consumo real del transformador y lo declarado "
        "por los abonados, con (30%) anomalías detectadas por IsolationForest en el patrón horario de carga."
    )

    if st.button("Ejecutar análisis de robo", type="primary"):
        with st.spinner("Ejecutando IsolationForest sobre todos los transformadores..."):
            ranking = api_get("/ml/robo/ranking/todos")
    else:
        ranking = api_get("/ml/robo/ranking/todos")

    if not ranking:
        st.info("Presiona el botón para ejecutar el análisis.")
    else:
        col_a, col_b, col_c, col_d = st.columns(4)
        alto_n = sum(1 for r in ranking if r["nivel_riesgo"] == "ALTO")
        medio_n = sum(1 for r in ranking if r["nivel_riesgo"] == "MEDIO")
        bajo_n = sum(1 for r in ranking if r["nivel_riesgo"] == "BAJO")
        normal_n = sum(1 for r in ranking if r["nivel_riesgo"] == "NORMAL")
        col_a.metric("Riesgo ALTO", alto_n)
        col_b.metric("Riesgo MEDIO", medio_n)
        col_c.metric("Riesgo BAJO", bajo_n)
        col_d.metric("Sin anomalías", normal_n)

        st.divider()

        df_robo = pd.DataFrame(ranking)

        # Agregar columna de semáforo visible en modo oscuro y claro
        _iconos_nivel = {"ALTO": "ALTO  [!]", "MEDIO": "MEDIO [~]", "BAJO": "BAJO  [-]", "NORMAL": "NORMAL [ok]"}
        df_robo["Semaforo"] = df_robo["nivel_riesgo"].map(_iconos_nivel).fillna(df_robo["nivel_riesgo"])

        df_robo = df_robo.rename(columns={
            "nombre": "Transformador",
            "distribuidora": "Distribuidora",
            "sector": "Sector",
            "total_abonados": "Abonados",
            "consumo_real_kwh": "Real (kWh)",
            "consumo_declarado_kwh": "Declarado (kWh)",
            "diferencia_pct": "Dif %",
            "anomaly_ratio_pct": "Anomalias %",
            "score_riesgo": "Score",
            "nivel_riesgo": "Nivel",
        })

        # Redondear columnas numéricas
        for col in ["Real (kWh)", "Declarado (kWh)", "Dif %", "Anomalias %", "Score"]:
            if col in df_robo.columns:
                df_robo[col] = df_robo[col].round(1)

        cols_tabla = ["Semaforo", "Transformador", "Distribuidora", "Sector", "Abonados",
                      "Real (kWh)", "Declarado (kWh)", "Dif %", "Anomalias %", "Score"]
        cols_tabla = [c for c in cols_tabla if c in df_robo.columns]

        st.dataframe(
            df_robo[cols_tabla],
            use_container_width=True,
            height=500, hide_index=True,
            column_config={
                "Semaforo": st.column_config.TextColumn("Estado", width="medium"),
                "Score":    st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%.1f"),
            },
        )

        st.divider()
        st.subheader("Score de riesgo por transformador")
        fig_robo = px.bar(
            df_robo.head(20),
            x="Transformador",
            y="Score",
            color="Nivel",
            color_discrete_map={
                "ALTO": "#e74c3c", "MEDIO": "#e67e22",
                "BAJO": "#f1c40f", "NORMAL": "#2ecc71",
            },
            title="Top 20 — Score de riesgo de robo",
        )
        fig_robo.add_hline(y=70, line_dash="dash", line_color="#e74c3c", annotation_text="Umbral ALTO")
        fig_robo.add_hline(y=40, line_dash="dash", line_color="#e67e22", annotation_text="Umbral MEDIO")
        fig_robo.update_layout(xaxis_tickangle=-45, height=380, margin=dict(t=50, b=80))
        st.plotly_chart(fig_robo, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 — PREDICCIÓN DE SOBRECARGA
# ══════════════════════════════════════════════════════════════════════════════
with tab_sobrecarga:
    st.subheader("Predicción de sobrecarga — Regresión polinomial sobre promedios diarios")
    st.caption(
        "Se ajusta una curva polinomial de grado 2 sobre la carga promedio diaria de los últimos 30 días "
        "y se proyecta hasta 60 días hacia adelante para estimar cuándo el transformador alcanzará el 90% de capacidad."
    )

    if st.button("Ejecutar predicciones de sobrecarga", type="primary"):
        with st.spinner("Calculando regresión para todos los transformadores..."):
            ranking_sob = api_get("/ml/sobrecarga/ranking/todos")
    else:
        ranking_sob = api_get("/ml/sobrecarga/ranking/todos")

    if not ranking_sob:
        st.info("Presiona el botón para ejecutar las predicciones.")
    else:
        # KPIs
        s1, s2, s3, s4 = st.columns(4)
        ya_sobre = [r for r in ranking_sob if r.get("dias_hasta_sobrecarga") == 0]
        inminentes = [r for r in ranking_sob if r.get("dias_hasta_sobrecarga") is not None and r["dias_hasta_sobrecarga"] <= 30]
        proximos = [r for r in ranking_sob if r.get("dias_hasta_sobrecarga") is not None and 30 < r["dias_hasta_sobrecarga"] <= 60]
        sin_riesgo = [r for r in ranking_sob if r.get("dias_hasta_sobrecarga") is None]
        s1.metric("Sobrecarga en 30 días", len(inminentes), f"{len(ya_sobre)} ya sobrecargados",
                  delta_color="inverse")
        s2.metric("Sobrecarga en 31-60 días", len(proximos))
        s3.metric("Sin riesgo proyectado", len(sin_riesgo))
        s4.metric("Carga promedio actual", f"{sum(r.get('carga_actual_pct', 0) for r in ranking_sob) / max(len(ranking_sob),1):.1f}%")

        st.divider()

        col_izq2, col_der2 = st.container(), st.container()  # tabla a todo el ancho y gráfico debajo

        with col_izq2:
            st.subheader("Ranking de riesgo")
            df_sob = pd.DataFrame(ranking_sob)
            df_sob["Estado"] = df_sob["dias_hasta_sobrecarga"].apply(
                lambda d: "YA EN SOBRECARGA [!!]" if d == 0
                else "INMINENTE [!]" if d is not None and d <= 30
                else ("PROXIMO  [~]" if d is not None and d <= 60 else "ESTABLE  [ok]")
            )
            df_sob["Dias hasta 90%"] = df_sob["dias_hasta_sobrecarga"].apply(
                lambda d: "ya superado" if d == 0 else f"{d} días" if d is not None else "—"
            )
            df_sob["Carga %"] = df_sob["carga_actual_pct"].round(1)
            cols_sob = ["Estado", "nombre", "distribuidora", "sector",
                        "capacidad_kva", "Carga %", "Dias hasta 90%"]
            cols_sob = [c for c in cols_sob if c in df_sob.columns]
            rename_map = {
                "nombre": "Transformador", "distribuidora": "Distribuidora",
                "sector": "Sector", "capacidad_kva": "Cap. kVA",
            }
            df_sob_show = df_sob[cols_sob].rename(columns=rename_map)

            st.dataframe(
                df_sob_show,
                use_container_width=True,
                height=520, hide_index=True,
                column_config={
                    "Estado": st.column_config.TextColumn("Estado", width="medium"),
                    "Carga %": st.column_config.ProgressColumn("Carga %", min_value=0, max_value=110, format="%.1f%%"),
                },
            )

        with col_der2:
            st.subheader("Proyección detallada")
            opciones_trans = [r["nombre"] for r in ranking_sob]
            sel_trans = st.selectbox("Selecciona un transformador", opciones_trans)
            trans_data = next((r for r in ranking_sob if r["nombre"] == sel_trans), None)

            if trans_data:
                hist = pd.DataFrame(trans_data.get("historico", []))
                proy = pd.DataFrame(trans_data.get("proyeccion_30d", []))

                fig_proy = go.Figure()

                if not hist.empty:
                    fig_proy.add_trace(go.Scatter(
                        x=hist["dia"],
                        y=hist["carga_pct"],
                        mode="lines+markers",
                        name="Histórico",
                        line=dict(color="#3498db", width=2),
                        marker=dict(size=4),
                    ))

                if not proy.empty:
                    x_proy = [len(hist) + i for i in proy["dia_futuro"]]
                    fig_proy.add_trace(go.Scatter(
                        x=x_proy,
                        y=proy["carga_pct"],
                        mode="lines",
                        name="Proyección",
                        line=dict(color="#e74c3c", width=2, dash="dash"),
                    ))

                fig_proy.add_hline(
                    y=90,
                    line_dash="dot",
                    line_color="#e74c3c",
                    annotation_text="Umbral crítico 90%",
                    annotation_position="top right",
                )
                fig_proy.add_hline(
                    y=70,
                    line_dash="dot",
                    line_color="#e67e22",
                    annotation_text="Advertencia 70%",
                    annotation_position="top right",
                )

                _d = trans_data.get("dias_hasta_sobrecarga")
                dias_str = ("YA EN SOBRECARGA" if _d == 0 else f"Llega al 90 % en {_d} días" if _d is not None
                            else "Sin riesgo en los próximos 60 días")
                fig_proy.update_layout(
                    title=f"{sel_trans} — {trans_data.get('capacidad_kva')} kVA | {dias_str}",
                    xaxis_title="Día",
                    yaxis_title="Carga (%)",
                    yaxis_range=[0, 120],
                    height=420,
                    legend=dict(orientation="h", y=-0.2),
                    margin=dict(t=60, b=60),
                )
                st.plotly_chart(fig_proy, use_container_width=True)

                s_col1, s_col2, s_col3 = st.columns(3)
                s_col1.metric("Carga actual", f"{trans_data.get('carga_actual_pct', 0):.1f}%")
                s_col2.metric("Capacidad", f"{trans_data.get('capacidad_kva')} kVA")
                s_col3.metric(
                    "Días para intervenir",
                    "Ya" if _d == 0 else (_d if _d is not None else "N/A"),
                    delta="Inminente" if _d is not None and _d <= 30 else None,
                    delta_color="inverse",
                )


# ══════════════════════════════════════════════════════════════════════════════
# TAB 5 — APAGONES (datos reales del OC-SENI + reportes ciudadanos)
# ══════════════════════════════════════════════════════════════════════════════
with tab_apagones:
    from datetime import datetime as _dt, time as _time

    st.subheader("Riesgo de apagón y reportes ciudadanos")
    st.caption(
        "Modelo entrenado con datos reales de potencia no servida del Organismo Coordinador "
        "del SENI (por hora y distribuidora) y clima de Open-Meteo. Los sectores muestran el "
        "riesgo de su distribuidora y los reportes de los vecinos."
    )

    pred = api_get("/apagones/prediccion")
    if pred:
        st.markdown(
            f"**Predicción para el {pred['dia_objetivo']}** · datos reales hasta el "
            f"{pred['datos_reales_hasta']} · umbral: {pred['umbral_mw']:.0f} MW no servidos"
            + ("" if pred.get("clima_pronostico") else " · ⚠️ sin pronóstico de clima")
        )
        cols = st.columns(len(pred["distribuidoras"]))
        for col, (dist, info) in zip(cols, pred["distribuidoras"].items()):
            col.metric(dist, info["nivel_dia"],
                       f"{info['horas_esperadas_apagon']} h esperadas con apagón", delta_color="off")

        filas = [{"distribuidora": d, "hora": h["hora"], "probabilidad": h["prob"]}
                 for d, info in pred["distribuidoras"].items() for h in info["horas"]]
        fig_pred = px.line(pd.DataFrame(filas), x="hora", y="probabilidad", color="distribuidora",
                           markers=True, range_y=[0, 1],
                           color_discrete_map={"EDENORTE": "#2e86de", "EDESUR": "#e67e22", "EDEESTE": "#27ae60"})
        fig_pred.update_layout(height=320, margin=dict(t=20, b=20), xaxis=dict(dtick=2),
                               yaxis_title="Probabilidad de apagón", legend=dict(orientation="h", y=-0.25))
        st.plotly_chart(fig_pred, use_container_width=True)
    else:
        st.info("Aún no hay predicción. Revisa que el modelo esté entrenado y que se haya "
                "sincronizado el histórico del OC (botón abajo).")

    col_mapa, col_form = st.columns([3, 2])

    with col_mapa:
        dias_sel = st.select_slider("Reportes de los últimos", options=[7, 14, 30, 90], value=30,
                                    format_func=lambda d: f"{d} días")
        geo = api_get(f"/apagones/sectores?dias={dias_sel}")
        if geo and geo.get("features"):
            m = mapa_real([18.475, -69.985], 13, mostrar=("municipios",))
            max_rep = max([f["properties"]["reportes"] for f in geo["features"]] + [1])

            def _estilo(feat):
                n = feat["properties"]["reportes"]
                return {"fillColor": COLORES_NIVEL.get(feat["properties"]["riesgo_nivel"], "#95a5a6"),
                        "color": "#333", "weight": 1, "fillOpacity": 0.25 + 0.5 * n / max_rep}

            folium.GeoJson(
                geo, style_function=_estilo,
                tooltip=folium.GeoJsonTooltip(
                    fields=["nombre", "distribuidora", "riesgo_nivel", "reportes", "horas_sin_luz"],
                    aliases=["Sector", "Distribuidora", "Riesgo hoy", "Reportes", "Horas sin luz"]),
            ).add_to(m)
            st_folium(cerrar_mapa(m), height=430, use_container_width=True, returned_objects=[])
            st.caption("Color = riesgo del modelo para la distribuidora · intensidad = cantidad de reportes.")
        else:
            st.warning("No hay sectores cargados. Ejecuta: python -m scripts.cargar_apagones")

    with col_form:
        st.markdown("**Reportar un apagón**")
        sectores_opts = {f["properties"]["nombre"]: f["properties"]["id"]
                         for f in (geo or {}).get("features", [])}
        with st.form("form_reporte", clear_on_submit=True):
            sector_nom = st.selectbox("Sector", sorted(sectores_opts) or ["(sin sectores)"])
            fecha = st.date_input("Fecha", value=_dt.now().date())
            c1, c2 = st.columns(2)
            h_ini = c1.time_input("Se fue la luz", value=_time(_dt.now().hour, 0))
            sigue = c2.checkbox("Todavía sin luz", value=False)
            h_fin = c2.time_input("Volvió", value=_time(min(_dt.now().hour + 1, 23), 0), disabled=sigue)
            programado = st.checkbox("Era un apagón programado/anunciado")
            st.markdown("Problemas visibles en la zona:")
            i1, i2 = st.columns(2)
            postes = i1.checkbox("Postes en mal estado")
            cables = i1.checkbox("Cables colgando")
            trafo = i2.checkbox("Transformador dañado")
            irreg = i2.checkbox("Conexiones irregulares")
            comentario = st.text_input("Comentario (opcional)", max_chars=500)
            enviar = st.form_submit_button("Enviar reporte", type="primary")
        if enviar and sector_nom in sectores_opts:
            inicio = _dt.combine(fecha, h_ini)
            cuerpo = {"sector_id": sectores_opts[sector_nom], "inicio": inicio.isoformat(),
                      "fin": None if sigue else _dt.combine(fecha, h_fin).isoformat(),
                      "programado": programado, "postes_mal_estado": postes, "cables_colgando": cables,
                      "transformador_danado": trafo, "conexiones_irregulares": irreg,
                      "comentario": comentario or None}
            try:
                r = requests.post(f"{API_URL}/apagones/reportes", json=cuerpo, timeout=10)
                if r.ok:
                    st.success(r.json()["mensaje"])
                    st.cache_data.clear()
                else:
                    st.error(r.json().get("detail", r.text))
            except Exception as e:
                st.error(f"No se pudo enviar: {e}")

    st.divider()
    hist = api_get("/apagones/historico?dias=60")
    if hist:
        df_h = pd.DataFrame(hist)
        st.markdown("**Energía no servida real (últimos 60 días, OC-SENI)**")
        fig_h = px.bar(df_h, x="dia", y="mwh", color="distribuidora", barmode="group",
                       color_discrete_map={"EDENORTE": "#2e86de", "EDESUR": "#e67e22", "EDEESTE": "#27ae60"})
        fig_h.update_layout(height=300, margin=dict(t=10, b=10), yaxis_title="MWh", xaxis_title="")
        st.plotly_chart(fig_h, use_container_width=True)

    with st.expander("Calidad del modelo (evaluado con meses que no vio al entrenar)"):
        meta = api_get("/apagones/modelo")
        if meta:
            comp = pd.DataFrame(meta["metricas_test"]).T
            st.dataframe(comp, use_container_width=True)
            st.caption(f"Entrenado con {meta['train']['horas']:,} horas reales "
                       f"({meta['train']['desde'][:10]} → {meta['train']['hasta'][:10]}); "
                       f"evaluado en {meta['test']['horas']:,} horas "
                       f"({meta['test']['desde'][:10]} → {meta['test']['hasta'][:10]}).")
        if st.button("Sincronizar ahora con el OC"):
            res = api_post("/apagones/sincronizar")
            if res:
                st.success(f"Sincronizado: {res}")
                st.cache_data.clear()


# ══════════════════════════════════════════════════════════════════════════════
# TAB — ZONAS DE ALTO CONSUMO Y AMPLIACIONES DE TRANSFORMADORES
# ══════════════════════════════════════════════════════════════════════════════
with tab_zonas:
    st.subheader("Dónde se está quedando corta la red")
    st.caption("Carga pico de los últimos 30 días frente a los kVA instalados, por sector. "
               "Un sector por encima del 80 % necesita refuerzo ANTES de que se queme un transformador.")
    st.warning("Mapa y red de transmisión: datos REALES (OpenStreetMap / satélite Esri). Transformadores, "
               "lecturas y ampliaciones: datos SIMULADOS hasta que una EDE comparta su inventario y sus "
               "mediciones; las EDE no publican la red de distribución.", icon="⚠️")
    zonas = api_get("/red/zonas")
    if zonas:
        dz = pd.DataFrame(zonas)
        c1, c2, c3 = st.columns(3)
        c1.metric("Transformadores saturados (≥100 %)", int(dz["saturados"].sum()))
        c2.metric("En riesgo (80-100 %)", int(dz["en_riesgo"].sum()))
        c3.metric("Sectores por encima del 80 %", int((dz["utilizacion_pct"] >= 80).sum()))
        cm, cg = st.columns([3, 2])
        with cm:
            mz = mapa_real([dz["lat"].mean(), dz["lon"].mean()], 8, mostrar=("provincias",))
            for _, z in dz.iterrows():
                u = z["utilizacion_pct"] or 0
                color = "#c0392b" if u >= 100 else "#e67e22" if u >= 80 else "#f1c40f" if u >= 60 else "#27ae60"
                folium.CircleMarker(
                    [z["lat"], z["lon"]], radius=6 + z["kva_instalados"] ** 0.5 / 4, color=color, fill=True,
                    fill_opacity=0.7,
                    tooltip=(f"<b>{z['sector']}</b><br>Utilización: {u:.0f} %<br>"
                             f"Saturados: {z['saturados']} · en riesgo: {z['en_riesgo']}<br>"
                             f"Ampliaciones registradas: {z['ampliaciones']}"),
                ).add_to(mz)
            st_folium(cerrar_mapa(mz), height=420, use_container_width=True, returned_objects=[])
        with cg:
            fz = px.bar(dz.head(15).iloc[::-1], x="utilizacion_pct", y="sector", orientation="h",
                        color="utilizacion_pct", color_continuous_scale="RdYlGn_r", range_color=[40, 110])
            fz.add_vline(x=80, line_dash="dash", line_color="orange")
            fz.add_vline(x=100, line_dash="dash", line_color="red")
            fz.update_layout(height=420, margin=dict(t=10, b=10), xaxis_title="% de capacidad en la punta",
                             yaxis_title="", coloraxis_showscale=False)
            st.plotly_chart(fz, use_container_width=True)
    else:
        st.info("No hay transformadores cargados.")

    st.divider()
    st.markdown("### Formulario: ¿por qué se amplía este transformador?")
    st.caption("Cada ampliación debe dejar registrado QUÉ carga nueva la provocó. Con esos datos se puede "
               "planificar la red por tipo de crecimiento (apartamentos, colmados, farmacias, talleres…) "
               "en vez de esperar a que el transformador se queme.")
    trafos = api_get("/red/transformadores") or []
    motivos_opts = api_get("/red/motivos") or []
    if trafos:
        etiquetas = {f"{t['codigo']} · {t['sector']} · {t['kva']:g} kVA": t for t in trafos}
        with st.form("form_ampliacion", clear_on_submit=True):
            sel = st.selectbox("Transformador", list(etiquetas))
            a1, a2, a3 = st.columns(3)
            estado = a1.radio("Estado", ["SOLICITUD", "REALIZADO"], horizontal=True)
            kva_nuevo = a2.selectbox("Capacidad nueva (kVA)", [25, 37.5, 50, 75, 100, 167, 250, 333, 500], index=3)
            por = a3.radio("Registra", ["tecnico", "ciudadano"], horizontal=True,
                           format_func=lambda x: "Técnico EDE" if x == "tecnico" else "Vecino")
            motivos_sel = st.multiselect("Motivo(s) — qué carga nueva apareció", motivos_opts)
            b1, b2, b3 = st.columns(3)
            viv = b1.number_input("Viviendas nuevas", 0, 2000, 0)
            neg = b2.number_input("Negocios nuevos", 0, 500, 0)
            kw = b3.number_input("Carga nueva estimada (kW)", 0.0, 5000.0, 0.0, step=5.0)
            averia = st.checkbox("Se amplió después de una avería o quema por sobrecarga")
            com = st.text_area("Detalle (ej.: casa de 1 nivel convertida en 6 apartamentos + farmacia en el 1.º piso)",
                               max_chars=800)
            ok = st.form_submit_button("Registrar", type="primary")
        if ok:
            if not motivos_sel:
                st.error("Indica al menos un motivo.")
            else:
                cuerpo = {"transformador_id": etiquetas[sel]["id"], "estado": estado, "kva_nuevo": kva_nuevo,
                          "motivos": motivos_sel, "nuevas_viviendas": int(viv), "nuevos_negocios": int(neg),
                          "carga_nueva_kw": kw or None, "hubo_averia": averia, "registrado_por": por,
                          "comentario": com or None}
                r = requests.post(f"{API_URL}/red/cambios", json=cuerpo, timeout=10)
                (st.success if r.ok else st.error)(r.json().get("mensaje") or r.json().get("detail"))
                st.cache_data.clear()

    resumen = api_get("/red/cambios/resumen")
    if resumen:
        st.markdown("**Qué está obligando a ampliar la red**")
        fr = px.bar(pd.DataFrame(resumen), x="casos", y="motivo", orientation="h",
                    hover_data=["kva_agregados"], color="kva_agregados", color_continuous_scale="Oranges")
        fr.update_layout(height=360, margin=dict(t=10, b=10), yaxis=dict(autorange="reversed"), yaxis_title="")
        st.plotly_chart(fr, use_container_width=True)
        with st.expander("Registro de ampliaciones"):
            st.dataframe(pd.DataFrame(api_get("/red/cambios") or []), use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB — FACTURA TRANSPARENTE
# ══════════════════════════════════════════════════════════════════════════════
with tab_factura:
    st.subheader("¿Te están cobrando lo justo?")
    tar = api_get("/red/tarifa")
    if not tar:
        st.warning("No se pudo cargar la tarifa.")
    else:
        st.caption(f"Compara tu factura con la tarifa oficial ({tar['fuente']}) y con lo que consumen tus "
                   "aparatos. No se guarda tu nombre, NIC ni dirección.")
        with st.expander("Cómo se calcula la tarifa BTS-1 (y la trampa de los 701 kWh)"):
            filas_t = []
            for ede, t in tar["tarifas"].items():
                b = t["bloques"]
                filas_t.append({"EDE": ede, "0-200": b[0][1], "201-300": b[1][1], "301-700": b[2][1],
                                "701+ (todo el consumo)": t["plano_701"], "Cargo fijo": t["cargo_fijo"]})
            st.dataframe(pd.DataFrame(filas_t), hide_index=True, use_container_width=True)
            st.markdown("Hasta 700 kWh se cobra por escalones. **Desde 701 kWh se cobra TODO el consumo al "
                        "precio más alto.** En EDESUR, 700 kWh cuestan unos RD$7 354 y 701 kWh unos RD$9 305: "
                        "un solo kWh de más sube la factura casi RD$2 000. Por eso un ciclo de 35 días o una "
                        "lectura acumulada pueden disparar la factura con el mismo consumo diario.")

        f1, f2 = st.columns([1, 1])
        with f1:
            st.markdown("**1. Tu factura**")
            ede = st.selectbox("Distribuidora", list(tar["tarifas"]), index=1)
            sector_f = st.text_input("Sector (opcional, para el mapa de quejas)")
            g1, g2, g3 = st.columns(3)
            dias = g1.number_input("Días facturados", 1, 120, 30)
            kwh = g2.number_input("kWh facturados", 0.0, 100000.0, 350.0, step=10.0)
            monto = g3.number_input("Monto (RD$)", 0.0, 10_000_000.0, 3500.0, step=100.0)
            lectura = st.radio("Tipo de lectura", ["no_se", "real", "estimada", "real_tras_estimada"],
                               horizontal=True,
                               format_func={"no_se": "No sé", "real": "Real", "estimada": "Estimada",
                                            "real_tras_estimada": "Real después de estimadas"}.get)
            st.markdown("Mes anterior (opcional)")
            h1, h2 = st.columns(2)
            kwh_ant = h1.number_input("kWh mes anterior", 0.0, 100000.0, 0.0, step=10.0)
            monto_ant = h2.number_input("Monto mes anterior (RD$)", 0.0, 10_000_000.0, 0.0, step=100.0)
        with f2:
            st.markdown("**2. Tus aparatos** (cantidad y horas de uso al día)")
            base = pd.DataFrame([{"aparato": n, "cantidad": 0, "horas": v["horas"]} for n, v in tar["aparatos"].items()])
            for n, c in [("Nevera / refrigerador", 1), ("Televisor", 1), ("Bombillo LED", 6), ("Abanico", 2),
                         ("Router / módem", 1)]:
                base.loc[base["aparato"] == n, "cantidad"] = c
            ed = st.data_editor(base, hide_index=True, use_container_width=True, height=420,
                                column_config={"aparato": st.column_config.TextColumn("Aparato", disabled=True),
                                               "cantidad": st.column_config.NumberColumn("Cant.", min_value=0, max_value=50),
                                               "horas": st.column_config.NumberColumn("Horas/día", min_value=0.0, max_value=24.0)})
        if st.button("Revisar mi factura", type="primary"):
            cuerpo = {"distribuidora": ede, "sector": sector_f or None, "dias": int(dias), "kwh": kwh, "monto": monto,
                      "lectura": lectura, "kwh_anterior": kwh_ant or None, "monto_anterior": monto_ant or None,
                      "aparatos": [{"aparato": r.aparato, "cantidad": int(r.cantidad), "horas": float(r.horas)}
                                   for r in ed.itertuples() if r.cantidad > 0]}
            r = requests.post(f"{API_URL}/red/factura/verificar", json=cuerpo, timeout=10)
            if not r.ok:
                st.error(r.text)
            else:
                res = r.json()
                m1, m2, m3 = st.columns(3)
                m1.metric("Según la tarifa oficial", f"RD${res['monto_tarifa']:,.0f}",
                          f"{monto - res['monto_tarifa']:+,.0f} vs. tu factura", delta_color="inverse")
                if res["consumo_aparatos"]:
                    m2.metric("Consumo esperado por tus aparatos", f"{res['consumo_aparatos']['kwh']:,.0f} kWh")
                m3.metric("Tu consumo llevado a 30 días", f"{res['kwh_equivalente_30_dias']:,.0f} kWh")
                iconos = {"ALTO": "🔴", "MEDIO": "🟠", "INFO": "🟢"}
                for h in res["hallazgos"]:
                    st.markdown(f"{iconos[h['nivel']]} **{h['titulo']}** — {h['detalle']}")
                if res["consumo_aparatos"] and res["consumo_aparatos"]["detalle"]:
                    st.plotly_chart(px.pie(pd.DataFrame(res["consumo_aparatos"]["detalle"]), names="aparato",
                                           values="kwh_periodo", hole=0.45, title="¿En qué se va tu consumo?")
                                    .update_layout(height=330, margin=dict(t=40, b=0)), use_container_width=True)
                if res["carta_reclamo"]:
                    st.markdown("**Reclamo listo para presentar en la oficina comercial o en Protecom:**")
                    st.code(res["carta_reclamo"], language=None)

    rf = api_get("/red/factura/resumen")
    if rf and rf.get("total"):
        st.divider()
        st.markdown(f"**Facturas revisadas por la comunidad: {rf['total']}** · con motivo de reclamo: "
                    f"{rf['con_reclamo']} · cobrado por encima de la tarifa: RD${rf['sobrecobro_total_rd']:,.0f}")
        st.plotly_chart(px.bar(pd.DataFrame(rf["hallazgos"]), x="casos", y="hallazgo", orientation="h")
                        .update_layout(height=280, margin=dict(t=10, b=10), yaxis_title="",
                                       yaxis=dict(autorange="reversed")), use_container_width=True)
