import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os
import glob
from streamlit_autorefresh import st_autorefresh

# ==================== CONFIGURACIÓN ====================
st.set_page_config(
    page_title="Monitor de Entregas Real-Time",
    layout="wide",
    initial_sidebar_state="expanded",
)

# CSS personalizado para mejorar la UI
st.markdown(
    """
    <style>
    .main {
        padding: 1rem;
    }

    .titulo-principal {
        font-size: 2.5rem;
        font-weight: 700;
        color: #1f77b4;
        margin-bottom: 0.5rem;
        text-align: center;
    }

    .subtitulo {
        font-size: 1.1rem;
        color: #666;
        text-align: center;
        margin-bottom: 2rem;
    }

    .seccion-titulo {
        font-size: 1.5rem;
        font-weight: 600;
        margin-top: 2rem;
        margin-bottom: 1rem;
        color: #333;
        border-left: 4px solid #1f77b4;
        padding-left: 1rem;
    }

    .stDateInput > div > div > input {
        font-size: 0.9rem;
        padding: 0.5rem;
    }
    </style>
""",
    unsafe_allow_html=True,
)

# Auto-refresco cada 10 segundos
st_autorefresh(interval=10000, key="datarefresh")


# ==================== FUNCIONES ====================
def obtener_datos():
    """Busca y carga el archivo de datos de entregas"""
    patron = "/home/asce/work/Datos/datos de entregas*"
    archivos_encontrados = glob.glob(patron)

    if not archivos_encontrados:
        return None

    archivo = archivos_encontrados[0]
    ext = os.path.splitext(archivo)[1].lower()

    try:
        if ext == ".csv":
            df = pd.read_csv(archivo, sep=None, engine="python", encoding="utf-8")
        elif ext in [".xlsx", ".xls"]:
            df = pd.read_excel(archivo)
        elif ext == ".ods":
            df = pd.read_excel(archivo, engine="odf")
        else:
            return None

        # Limpieza de nombres de columnas
        df.columns = [" ".join(str(c).split()) for c in df.columns]
        return df

    except Exception as e:
        st.error(f"❌ Error al leer el archivo {archivo}: {e}")
        return None


def procesar_datos(df):
    """Procesa y calcula métricas del dataframe"""
    # Asegurar tipos de datos
    df["Fecha"] = pd.to_datetime(df["Fecha"], errors="coerce")

    columnas_num = ["Valor Venta", "Costo Entrega"]
    for col in columnas_num:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    # Cálculos de rentabilidad
    df["Margen_RD$"] = df["Valor Venta"] - df["Costo Entrega"]
    df["%_Margen"] = (df["Margen_RD$"] / df["Valor Venta"].replace(0, 1)) * 100

    return df


def calcular_metricas(df, pe_referencia):
    """
    Calcula métricas clave del negocio
    pe_referencia: Punto de equilibrio de referencia (calculado con todos los datos)
    """
    venta_total = df["Valor Venta"].sum()
    costo_total = df["Costo Entrega"].sum()
    margen_total = venta_total - costo_total

    # Margen promedio del subset filtrado
    margen_promedio = df["%_Margen"].mean()

    # Viajes críticos usando PE de referencia FIJO
    viajes_rojo = len(df[df["%_Margen"] < pe_referencia])
    total_viajes = len(df)

    # Tasa de éxito
    tasa_exito = ((total_viajes - viajes_rojo) / total_viajes * 100) if total_viajes > 0 else 0

    return {
        "venta_total": venta_total,
        "costo_total": costo_total,
        "margen_total": margen_total,
        "margen_promedio": margen_promedio,
        "viajes_rojo": viajes_rojo,
        "total_viajes": total_viajes,
        "tasa_exito": tasa_exito
    }


def calcular_pe_global(df):
    """
    Calcula el Punto de Equilibrio GLOBAL (con todos los datos)
    Este valor se usa como referencia fija
    """
    venta_media = df["Valor Venta"].mean()
    costo_medio = df["Costo Entrega"].mean()
    pe = (costo_medio / venta_media * 100) if venta_media != 0 else 0
    return pe


def crear_gauge(valor, pe, titulo="Estado de Ganancia General"):
    """Crea el medidor de ganancia (gauge) con colores correctos según rendimiento"""

    # Determinar el color de la barra según el rendimiento
    if valor < pe:
        bar_color = "#FF4B4B"  # ROJO - Malo
    elif valor < pe + 15:
        bar_color = "#FFA500"  # AMARILLO - Regular
    else:
        bar_color = "#00CC96"  # VERDE - Bueno

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number+delta",
            value=valor,
            domain={"x": [0, 1], "y": [0, 1]},
            title={"text": titulo, "font": {"size": 20, "color": "#333"}},
            number={"suffix": "%", "font": {"size": 48}},
            delta={
                "reference": pe,
                "increasing": {"color": "#00CC96"},  # Verde cuando sube es bueno
                "decreasing": {"color": "#FF4B4B"}   # Rojo cuando baja es malo
            },
            gauge={
                "axis": {"range": [0, 100], "tickwidth": 1, "tickcolor": "#666"},
                "bar": {"color": bar_color, "thickness": 0.75},
                "bgcolor": "white",
                "borderwidth": 2,
                "bordercolor": "#ccc",
                "steps": [
                    {"range": [0, pe], "color": "#ffcdd2"},           # Rojo claro - CRÍTICO
                    {"range": [pe, pe + 15], "color": "#fff3e0"},     # Amarillo claro - PRECAUCIÓN
                    {"range": [pe + 15, 100], "color": "#c8e6c9"},    # Verde claro - ÓPTIMO
                ],
                "threshold": {
                    "line": {"color": "#333", "width": 3},
                    "thickness": 0.75,
                    "value": pe,
                },
            },
        )
    )

    fig.update_layout(
        height=300,
        margin=dict(t=60, b=20, l=20, r=20),
        paper_bgcolor="rgba(0,0,0,0)",
        font={"family": "Arial, sans-serif"},
    )

    return fig


# ==================== CARGA DE DATOS ====================
df_raw = obtener_datos()

if df_raw is None:
    st.markdown(
        "<h1 class='titulo-principal'>⚠️ No se encontró el archivo de datos</h1>",
        unsafe_allow_html=True,
    )
    st.info(
        "📁 Por favor, asegúrate de que existe un archivo llamado 'datos de entregas' (.csv, .xlsx o .ods) en el directorio /home/asce/work/Datos/"
    )
    st.stop()

# Procesar datos
df_raw = procesar_datos(df_raw)

# CALCULAR PUNTO DE EQUILIBRIO GLOBAL (FIJO) - NO CAMBIA CON FILTROS
PE_GLOBAL = calcular_pe_global(df_raw)

# ==================== SIDEBAR - FILTROS ====================
with st.sidebar:
    st.title("⚙️ Filtros")
    st.markdown("---")

    # Calcular fechas min y max
    f_min = df_raw["Fecha"].min().date()
    f_max = df_raw["Fecha"].max().date()

    # Filtro de Fecha
    st.subheader("📅 Período")

    col_fecha1, col_fecha2 = st.columns(2)

    with col_fecha1:
        fecha_inicio = st.date_input(
            "Desde:",
            value=f_min,
            min_value=f_min,
            max_value=f_max,
            key="fecha_inicio"
        )

    with col_fecha2:
        fecha_fin = st.date_input(
            "Hasta:",
            value=f_max,
            min_value=f_min,
            max_value=f_max,
            key="fecha_fin"
        )

    # Crear tupla de rango
    rango = (fecha_inicio, fecha_fin)

    st.markdown("---")

    # Filtro de Zona
    st.subheader("📍 Zonas de Entrega")

    zonas = sorted(df_raw["Colonia (Zona)"].unique())

    # Opción para filtrar
    opcion_zona = st.radio(
        "Modo de selección:",
        options=["📋 Todas las zonas", "🎯 Zonas específicas"],
        index=0,
        help="Elige si quieres ver todas las zonas o filtrar por zonas específicas"
    )

    if opcion_zona == "📋 Todas las zonas":
        sel_zonas = zonas
        st.success(f"✅ Mostrando todas las {len(zonas)} zonas")
    else:
        # Mostrar selector desplegable solo cuando se elige "específicas"
        sel_zonas = st.multiselect(
            "Selecciona las zonas:",
            options=zonas,
            default=zonas,
            help="Selecciona una o más zonas para filtrar"
        )

        if not sel_zonas:
            st.warning("⚠️ Selecciona al menos una zona")
        else:
            st.info(f"📊 {len(sel_zonas)} de {len(zonas)} zonas seleccionadas")

    st.markdown("---")

    # Info adicional
    st.info("🔄 Dashboard actualizado cada 10 segundos")
    st.caption(f"📊 Total de registros: {len(df_raw)}")
    st.caption(f"📌 PE Global Fijo: {PE_GLOBAL:.1f}%")

# Aplicar filtros
if sel_zonas:
    mask = (
        (df_raw["Fecha"].dt.date >= rango[0])
        & (df_raw["Fecha"].dt.date <= rango[1])
        & (df_raw["Colonia (Zona)"].isin(sel_zonas))
    )
    df = df_raw[mask].copy()
else:
    df = df_raw.copy()

if len(df) == 0:
    st.warning("⚠️ No hay datos para los filtros seleccionados")
    st.stop()

# Calcular métricas usando PE_GLOBAL como referencia
metricas = calcular_metricas(df, PE_GLOBAL)


# ==================== HEADER ====================
st.markdown(
    "<h1 class='titulo-principal'>🚀 Dashboard de Rentabilidad Logística</h1>",
    unsafe_allow_html=True,
)
st.markdown(
    "<p class='subtitulo'>Monitor en tiempo real del rendimiento de entregas</p>",
    unsafe_allow_html=True,
)

# ==================== KPIs SUPERIORES ====================
st.markdown(
    "<div class='seccion-titulo'>📊 Indicadores Clave</div>", unsafe_allow_html=True
)

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    # Venta Total
    delta_color = "normal" if metricas['margen_promedio'] > PE_GLOBAL else "inverse"
    st.metric(
        label="💰 Venta Total",
        value=f"RD$ {metricas['venta_total']:,.0f}",
        delta=f"{metricas['margen_promedio']:.1f}% margen",
        delta_color=delta_color
    )

with col2:
    # Total Entregas
    st.metric(
        label="📦 Total Entregas",
        value=f"{metricas['total_viajes']}",
        delta=f"{metricas['tasa_exito']:.1f}% exitosas",
        delta_color="normal"
    )

with col3:
    # Punto de Equilibrio GLOBAL (FIJO)
    st.metric(
        label="⚖️ Punto Equilibrio",
        value=f"{PE_GLOBAL:.1f}%",
        delta="Referencia Global",
        delta_color="off",
        help="Punto de Equilibrio calculado con TODOS los datos. No cambia con los filtros."
    )

with col4:
    # Margen Neto
    margen_porcentaje = (metricas['margen_total']/metricas['venta_total']*100) if metricas['venta_total'] > 0 else 0
    delta_color = "normal" if margen_porcentaje > 0 else "inverse"
    st.metric(
        label="📈 Margen Neto",
        value=f"RD$ {metricas['margen_total']:,.0f}",
        delta=f"{margen_porcentaje:.1f}%",
        delta_color=delta_color
    )

with col5:
    # Entregas Críticas (usando PE GLOBAL)
    porcentaje_criticos = (metricas['viajes_rojo']/metricas['total_viajes']*100) if metricas['total_viajes'] > 0 else 0
    st.metric(
        label="🔴 Entregas Críticas",
        value=f"{metricas['viajes_rojo']}",
        delta=f"{porcentaje_criticos:.1f}% bajo PE",
        delta_color="inverse",
        help=f"Entregas con margen < {PE_GLOBAL:.1f}% (PE Global)"
    )

st.markdown("---")

# ==================== MEDIDOR PRINCIPAL ====================
st.markdown(
    "<div class='seccion-titulo'>🎯 Estado General de Rentabilidad</div>",
    unsafe_allow_html=True,
)

col_gauge1, col_gauge2 = st.columns([2, 1])

with col_gauge1:
    fig_gauge = crear_gauge(metricas["margen_promedio"], PE_GLOBAL)
    st.plotly_chart(fig_gauge, use_container_width=True)

with col_gauge2:
    st.markdown("### 📋 Interpretación")

    if metricas["margen_promedio"] < PE_GLOBAL:
        st.error("🔴 **ZONA CRÍTICA**")
        st.markdown("""
        - Margen por debajo del punto de equilibrio
        - Se requiere acción inmediata
        - Revisar costos y rutas
        """)
    elif metricas["margen_promedio"] < PE_GLOBAL + 15:
        st.warning("🟡 **ZONA DE PRECAUCIÓN**")
        st.markdown("""
        - Margen aceptable pero ajustado
        - Monitorear de cerca
        - Buscar oportunidades de mejora
        """)
    else:
        st.success("🟢 **ZONA ÓPTIMA**")
        st.markdown("""
        - Excelente rentabilidad
        - Operación saludable
        - Mantener estándares actuales
        """)

    # Estadísticas rápidas
    st.metric("Costo Total", f"RD$ {metricas['costo_total']:,.0f}")
    st.info(f"📊 PE Global: {PE_GLOBAL:.1f}%\n\nCalculado con todos los datos")

st.markdown("---")

# ==================== GRÁFICOS DE ANÁLISIS ====================
st.markdown(
    "<div class='seccion-titulo'>📈 Análisis por Zona y Trabajador</div>",
    unsafe_allow_html=True,
)

col_chart1, col_chart2 = st.columns(2)

with col_chart1:
    # Gráfico de barras por zona
    fig_zona = px.bar(
        df,
        x="Colonia (Zona)",
        y="%_Margen",
        color="Trabajador",
        title="Rentabilidad por Zona",
        labels={"%_Margen": "Margen (%)", "Colonia (Zona)": "Zona"},
        height=400,
    )

    fig_zona.add_hline(
        y=PE_GLOBAL,
        line_dash="dash",
        line_color="red",
        annotation_text=f"PE Global: {PE_GLOBAL:.1f}%",
        annotation_position="right",
    )

    fig_zona.update_layout(
        xaxis_tickangle=-45,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    st.plotly_chart(fig_zona, use_container_width=True)

with col_chart2:
    # Gráfico de distribución por trabajador
    resumen_trabajador = (
        df.groupby("Trabajador")
        .agg({"%_Margen": "mean", "Valor Venta": "sum"})
        .reset_index()
    )

    fig_trabajador = px.bar(
        resumen_trabajador,
        x="Trabajador",
        y="%_Margen",
        title="Rendimiento Promedio por Trabajador",
        labels={"%_Margen": "Margen Promedio (%)", "Trabajador": "Trabajador"},
        color="%_Margen",
        color_continuous_scale=["#FF4B4B", "#FFA500", "#00CC96"],
        height=400,
    )

    fig_trabajador.add_hline(
        y=PE_GLOBAL,
        line_dash="dash",
        line_color="red",
        annotation_text=f"PE Global: {PE_GLOBAL:.1f}%",
        annotation_position="right",
    )

    st.plotly_chart(fig_trabajador, use_container_width=True)

# ==================== ANÁLISIS DE ENTREGAS CRÍTICAS ====================
st.markdown("---")
st.markdown(
    "<div class='seccion-titulo'>⚠️ Análisis de Entregas Críticas por Zona</div>",
    unsafe_allow_html=True,
)

# Calcular entregas críticas por zona
df['Es_Critica'] = df['%_Margen'] < PE_GLOBAL
analisis_zona = df.groupby('Colonia (Zona)').agg({
    'Es_Critica': 'sum',
    'Fecha': 'count',
    '%_Margen': 'mean'
}).reset_index()

analisis_zona.columns = ['Zona', 'Entregas Críticas', 'Total Entregas', 'Margen Promedio']
analisis_zona['% Críticas'] = (analisis_zona['Entregas Críticas'] / analisis_zona['Total Entregas'] * 100)
analisis_zona['Entregas Exitosas'] = analisis_zona['Total Entregas'] - analisis_zona['Entregas Críticas']

# Ordenar por porcentaje de críticas
analisis_zona = analisis_zona.sort_values('% Críticas', ascending=False)

col_analisis1, col_analisis2 = st.columns([1, 1])

with col_analisis1:
    st.markdown("#### 📊 Detalle por Zona")

    # Crear tabla visual
    for _, row in analisis_zona.iterrows():
        if row['% Críticas'] > 50:
            emoji = "🔴"
        elif row['% Críticas'] > 25:
            emoji = "🟡"
        else:
            emoji = "🟢"

        with st.container():
            col1, col2, col3 = st.columns([2, 1, 1])
            with col1:
                st.write(f"{emoji} **{row['Zona']}**")
            with col2:
                st.write(f"{int(row['Entregas Críticas'])}/{int(row['Total Entregas'])} críticas")
            with col3:
                st.write(f"{row['% Críticas']:.1f}%")

with col_analisis2:
    st.markdown("#### 💡 Explicación")
    st.info(f"""
    **Punto de Equilibrio Global:** {PE_GLOBAL:.1f}%

    Este PE se calcula con **TODOS los datos** y **NO cambia** con los filtros.

    **¿Por qué usar PE Global Fijo?**
    - ✅ Consistencia: Misma referencia siempre
    - ✅ Comparabilidad: Puedes comparar zonas entre sí
    - ✅ Realidad del negocio: Refleja el costo real promedio

    **Entregas Críticas:** Son entregas individuales que tienen margen por debajo del PE Global.

    Una zona puede tener buen promedio pero tener entregas críticas individuales.
    """)

st.markdown("---")

# ==================== TABLA DE DESEMPEÑO ====================
st.markdown(
    "<div class='seccion-titulo'>💰 Detalle de Desempeño y Pagos</div>",
    unsafe_allow_html=True,
)

# Preparar datos de resumen
resumen = (
    df.groupby("Trabajador")
    .agg(
        {
            "%_Margen": "mean",
            "Valor Venta": "sum",
            "Margen_RD$": "sum",
            "Fecha": "count",
        }
    )
    .reset_index()
)

resumen.columns = [
    "Trabajador",
    "Margen Promedio (%)",
    "Venta Total (RD$)",
    "Ganancia Total (RD$)",
    "Entregas",
]


# Clasificación de estatus usando PE_GLOBAL
def clasificar_estatus(margen):
    if margen < PE_GLOBAL:
        return "🔴 PENALIZAR"
    elif margen < PE_GLOBAL + 15:
        return "🟡 PAGO PARCIAL"
    else:
        return "✅ PAGO COMPLETO"


resumen["Estatus de Pago"] = resumen["Margen Promedio (%)"].apply(clasificar_estatus)

# Ordenar por margen
resumen = resumen.sort_values("Margen Promedio (%)", ascending=False)

# Formatear números
resumen["Venta Total (RD$)"] = resumen["Venta Total (RD$)"].apply(
    lambda x: f"RD$ {x:,.0f}"
)
resumen["Ganancia Total (RD$)"] = resumen["Ganancia Total (RD$)"].apply(
    lambda x: f"RD$ {x:,.0f}"
)
resumen["Margen Promedio (%)"] = resumen["Margen Promedio (%)"].apply(
    lambda x: f"{x:.1f}%"
)

# Mostrar tabla
st.dataframe(
    resumen,
    use_container_width=True,
    hide_index=True,
    column_config={
        "Trabajador": st.column_config.TextColumn("👤 Trabajador", width="medium"),
        "Entregas": st.column_config.NumberColumn("📦 Entregas", width="small"),
        "Margen Promedio (%)": st.column_config.TextColumn(
            "📊 Margen %", width="small"
        ),
        "Venta Total (RD$)": st.column_config.TextColumn("💵 Venta", width="medium"),
        "Ganancia Total (RD$)": st.column_config.TextColumn(
            "💰 Ganancia", width="medium"
        ),
        "Estatus de Pago": st.column_config.TextColumn("✅ Estado", width="medium"),
    },
)

# ==================== FOOTER ====================
st.markdown("---")
col_f1, col_f2, col_f3 = st.columns(3)
with col_f1:
    st.caption(
        "📅 Última actualización: " + pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")
    )
with col_f2:
    st.caption(f"📊 Registros mostrados: {len(df)} de {len(df_raw)}")
with col_f3:
    st.caption("🔄 Auto-refresh: 10 segundos")
