# Geoportal Eléctrico RD — Documentación del Sistema

## Índice
1. [Visión general](#1-visión-general)
2. [Arquitectura técnica](#2-arquitectura-técnica)
3. [Mapa de Red](#3-mapa-de-red)
   - 3.1 [Mapa de Calor](#31-mapa-de-calor)
   - 3.2 [Vista Detallada](#32-vista-detallada)
4. [Panel de Alertas](#4-panel-de-alertas)
5. [Detección de Robo](#5-detección-de-robo)
6. [Predicción de Sobrecarga](#6-predicción-de-sobrecarga)
7. [Objetivo final del sistema](#7-objetivo-final-del-sistema)

---

## 1. Visión general

El **Geoportal Eléctrico RD** es una plataforma de monitoreo inteligente diseñada para que las empresas distribuidoras de energía eléctrica de la República Dominicana — **EDESUR**, **ESTE** y **EDENORTE** — puedan supervisar en tiempo real el estado de su red de transformadores, detectar consumo irregular (robo de energía) y anticipar fallas antes de que ocurran.

El sistema responde tres preguntas críticas del negocio:

| Pregunta | Módulo que responde |
|---|---|
| ¿Qué zonas tienen mayor consumo y cuáles están al límite? | Mapa de Red |
| ¿Qué transformadores están generando alertas ahora mismo? | Panel de Alertas |
| ¿Hay sectores donde se está robando energía? | Detección de Robo |
| ¿Cuándo un transformador va a colapsar? | Predicción de Sobrecarga |

---

## 2. Arquitectura técnica

```
Lecturas de campo / Telemetría
         │
         ▼
  PostgreSQL + PostGIS          ← Base de datos geoespacial
  (servidor de la red local)
         │
         ▼
  FastAPI (Puerto 8000)         ← API REST con caché Redis
         │
  Redis (Puerto 6380)           ← Caché de resultados ML (10 min)
         │
         ▼
  Streamlit + Folium            ← Interfaz visual interactiva
  (Puerto 8508)
```

**Tablas principales:**

| Tabla | Contenido |
|---|---|
| `transformadores` | Ubicación GPS, capacidad kVA, distribuidora, sector |
| `abonados` | Clientes registrados por transformador y su consumo mensual declarado |
| `lecturas_transformador` | Lecturas horarias de carga (kVA) por cada transformador |
| `alertas` | Alertas generadas por sobrecarga o sospecha de robo |

---

## 3. Mapa de Red

### 3.1 Mapa de Calor

**¿Qué muestra?**
Una representación visual de la **intensidad** de una variable a lo largo del territorio dominicano. Las zonas con color rojo intenso representan alta actividad; las zonas azules representan baja actividad.

**¿Qué información transmite?**
Permite identificar de un vistazo:
- Dónde se concentra la mayor **demanda de energía** (carga en kVA)
- Qué sectores tienen transformadores operando cerca de su **límite de capacidad**
- Dónde hay mayor **densidad de alertas activas**

**Variables disponibles:**
| Variable | Lo que muestra |
|---|---|
| Carga actual (kVA) | Cuánta energía está entregando cada transformador en este momento |
| % de Capacidad | Qué tan cerca está cada transformador de su límite máximo |
| Alertas activas | Concentración geográfica de problemas detectados |

**¿Cómo se construyó?**
Utiliza `folium.plugins.HeatMap`. Cada transformador aporta un punto con coordenadas GPS y un peso numérico proporcional a la variable seleccionada. El peso se normaliza entre 0 y 1 para que el gradiente de color sea consistente sin importar la escala de la variable. El gradiente va de azul (bajo) → verde → naranja → rojo (alto).

**¿Para qué sirve?**
Para que el operador de la distribuidora tenga una **vista ejecutiva** del estado de la red sin necesidad de revisar cada punto individualmente. Es la primera pantalla que debe mirar al empezar el turno.

**Límites administrativos opcionales:**
Se puede superponer el contorno de Regiones o Provincias como referencia geográfica, sin relleno de color para no interferir con el heatmap.

---

### 3.2 Vista Detallada

**¿Qué muestra?**
Cada transformador como un punto circular coloreado según su estado de carga en las últimas 24 horas. Al hacer clic en un punto se despliega un popup con todos los datos del transformador.

**Sistema de colores:**

| Color | Estado | Significado |
|---|---|---|
| Verde | Normal | Carga por debajo del 70% de capacidad — operación saludable |
| Naranja | Advertencia | Carga entre 70% y 90% — monitorear de cerca |
| Rojo | Crítico | Carga superior al 90% — intervención necesaria |
| Gris | Sin datos | No hay lecturas recientes |

**¿Qué información transmite el popup?**
- Nombre y código del transformador
- Distribuidora y sector geográfico
- Capacidad en kVA y carga actual en kVA
- Barra visual de % de carga
- Número de usuarios activos conectados
- Cantidad de alertas activas sin resolver
- Fecha y hora de la última lectura registrada

**¿Cómo se construyó?**
Utiliza `folium.CircleMarker` con coordenadas GPS de cada transformador. El color se determina tomando el **máximo de carga registrado en las últimas 24 horas** (no el último punto), para que aunque se consulte de madrugada, el estado refleje el pico del día.

**¿Para qué sirve?**
Para que el técnico de campo o el supervisor operativo identifique exactamente **qué transformadores** necesitan atención y dónde están ubicados, con suficiente detalle para despachar una cuadrilla.

---

## 4. Panel de Alertas

**¿Qué muestra?**
Todas las alertas activas (no resueltas) del sistema, clasificadas por tipo y nivel de criticidad.

**Tipos de alerta:**
| Tipo | Causa |
|---|---|
| SOBRECARGA | La carga del transformador superó el 90% de su capacidad |
| ROBO | La diferencia entre el consumo real y el declarado supera el umbral |
| FALLA | Anomalía operativa registrada manualmente |

**Niveles:**
| Nivel | Criterio |
|---|---|
| CRITICO | Supera el 100% de capacidad, o diferencia de robo > 35% |
| ADVERTENCIA | Entre 70-100% de capacidad, o diferencia de robo 15-35% |

**Gráficos complementarios:**
- **Barras por distribuidora**: Muestra cuántas alertas tiene cada empresa (EDESUR, ESTE, EDENORTE) desglosadas por tipo, para comparar quién tiene más problemas.
- **Dona por nivel**: Proporción entre alertas CRÍTICAS y de ADVERTENCIA en el sistema completo.

**¿Cómo se construyó?**
Las alertas se generan automáticamente al insertar una lectura que supera los umbrales definidos (endpoint `POST /lecturas`). También el script de seed las genera según el escenario de cada transformador simulado.

**¿Para qué sirve?**
Es la **bandeja de entrada de emergencias** de la distribuidora. El operador puede ordenar las alertas por distribuidora, tipo o nivel para priorizar la respuesta. En una operación real, esta pantalla estaría proyectada en el centro de control y se actualizaría cada 30 segundos.

---

## 5. Detección de Robo

**¿Qué muestra?**
Un ranking de todos los transformadores ordenados por su **score de riesgo de robo**, calculado mediante dos métodos complementarios.

**El problema que resuelve:**
Si un transformador entrega 100 kWh al mes pero la suma del consumo declarado por todos sus abonados es solo 60 kWh, hay 40 kWh que alguien está consumiendo sin pagar. Eso es robo de energía. El sistema detecta esta brecha.

**Método 1 — Regla de negocio (70% del score):**
```
consumo_real       = Σ (carga_kVA × 0.85 × 1h) por cada lectura del mes
consumo_declarado  = Σ (consumo_mensual_kwh de abonados) × fracción del período

diferencia % = (consumo_real - consumo_declarado) / consumo_real × 100
```
Una diferencia mayor al 15% ya es sospechosa. Mayor al 30% es robo casi seguro.

**Método 2 — IsolationForest (30% del score):**
Se entrena un modelo de detección de anomalías (`sklearn.ensemble.IsolationForest`) con el historial de lecturas horarias de cada transformador. Las características usadas son:
- % de carga normalizado
- Hora del día (normalizada 0-1)
- Día de la semana (normalizada 0-1)
- Número de usuarios activos (normalizado)

El modelo aprende el **patrón normal** de ese transformador y marca como anómalas las lecturas que no encajan. Un patrón típico de robo es carga alta de madrugada (1-4 AM) cuando los abonados legítimos duermen pero las conexiones clandestinas operan.

**Score final:**
```
score = (diferencia_pct / 30) × 70  +  (ratio_anomalias × 2) × 30
```

**Niveles de riesgo:**
| Nivel | Score | Acción recomendada |
|---|---|---|
| ALTO | ≥ 70 | Inspección de campo inmediata |
| MEDIO | 40-69 | Auditoría programada en 30 días |
| BAJO | 15-39 | Monitoreo reforzado |
| NORMAL | < 15 | Sin acción requerida |

**Gráfico de barras:**
Visualiza los 20 transformadores con mayor score. Las líneas punteadas muestran los umbrales ALTO (70) y MEDIO (40).

**¿Para qué sirve?**
Para que el departamento de pérdidas técnicas y comerciales de la distribuidora dirija sus inspecciones de campo hacia los sectores con mayor probabilidad de robo, en lugar de hacer recorridos aleatorios. Reduce el costo operativo y aumenta la tasa de detección.

---

## 6. Predicción de Sobrecarga

**¿Qué muestra?**
Para cada transformador, **cuántos días faltan** antes de que su carga pico diaria supere el 90% de su capacidad nominal.

**El problema que resuelve:**
Un transformador que llega al 100% de carga se deteriora aceleradamente y puede fallar en caliente, dejando sin servicio a todo un sector. La distribuidora necesita saber **con anticipación** cuándo debe reemplazar o reforzar un transformador, para planificar la inversión y los recursos.

**¿Cómo funciona el modelo?**

1. Se toman las lecturas de los últimos 30 días y se extrae el **pico de carga por día** (máximo del día, no promedio).

2. Se ajusta una **regresión polinomial de grado 2** sobre esos 30 puntos:
```
carga_pico(día) = a × día² + b × día + c
```

3. Se proyecta la curva hacia adelante 60 días y se identifica en qué día la función supera el **90% de la capacidad** del transformador.

4. Si la curva tiene tendencia ascendente y cruza el umbral dentro de 30 días → **INMINENTE**.

**Gráfico de proyección:**
- Línea azul sólida: historial real de carga pico diaria (30 días)
- Línea roja discontinua: proyección del modelo (30 días siguientes)
- Línea punteada roja: umbral crítico del 90%
- Línea punteada naranja: zona de advertencia del 70%

**¿Por qué pico diario y no promedio?**
El daño al transformador lo causa la **sobrecarga en el momento**, no el promedio del día. Un transformador que opera al 40% de carga 20 horas y al 120% durante 4 horas está siendo dañado, aunque su promedio sea 56%.

**Ranking:**
Los transformadores se ordenan primero por urgencia (menos días hasta sobrecarga primero), y luego por carga actual para los que no tienen riesgo proyectado en 60 días.

**¿Para qué sirve?**
Para que el departamento de planificación de la distribuidora programe el **reemplazo o refuerzo de transformadores** con meses de anticipación, evitando:
- Apagones de emergencia
- Daños a equipos por sobrecarga
- Pérdida de ingresos por interrupción del servicio
- Multas regulatorias por mala calidad del servicio

---

## 7. Objetivo final del sistema

El Geoportal Eléctrico RD tiene como objetivo convertir los datos operativos de la red de distribución eléctrica — lecturas de medidores, información de abonados, coordenadas de infraestructura — en **inteligencia accionable** para tres perfiles de usuario:

| Perfil | Lo que necesita | Módulo que lo sirve |
|---|---|---|
| **Supervisor de operaciones** | Ver el estado de la red de un vistazo | Mapa de Calor + KPIs |
| **Técnico de campo** | Saber exactamente a dónde ir y por qué | Vista Detallada + Panel de Alertas |
| **Departamento de pérdidas** | Identificar dónde se roba energía | Detección de Robo |
| **Planificación de red** | Anticipar cuándo ampliar capacidad | Predicción de Sobrecarga |

La plataforma está diseñada para que el técnico que empieza su turno en 3 minutos pueda saber:
1. Si hay algo crítico en la red ahora mismo (Mapa de Calor → Rojo)
2. Exactamente qué transformador es y dónde está (Vista Detallada → Popup)
3. Si la emergencia es por sobrecarga o por robo (Panel de Alertas)
4. Y si no hay emergencias hoy, en qué sector deberá intervenir en los próximos 15 días (Predicción de Sobrecarga)

---

## 8. Módulo de Apagones (datos reales del OC-SENI)

**Qué responde:** ¿qué probabilidad hay de apagón en cada hora de mañana, por distribuidora? ¿Qué sectores reportan más apagones?

### Datos reales
| Fuente | Contenido | Script |
|---|---|---|
| OC-SENI, *Potencia No Servida* | MW no servidos por hora, distribuidora y 14 causas, desde 2019 (2.889 días completos) | `python -m etl.oc_potencia_no_servida` |
| Open-Meteo (ERA5 / pronóstico) | Temperatura, humedad, lluvia, viento y ráfagas por hora | `python -m etl.clima_open_meteo` |
| Reportes ciudadanos | Inicio/fin, programado, estado de la infraestructura (sin nombre ni correo) | formulario en la pestaña *Apagones* |

### Modelo
- Objetivo: hora con **≥ 10 MW** no servidos en una distribuidora.
- Solo usa información con ≥ 24 h de antigüedad (predicción del día siguiente) + calendario + clima.
- `HistGradientBoostingClassifier`, validación temporal (train jul-2020→jun-2025, test jul-2025→nov-2026).
- Test: **AUC-ROC 0,829** (IC95 0,821–0,837) vs climatología 0,770 y persistencia 0,663; Brier 0,150 vs 0,175.
- El clima aporta poco (AUC 0,826 sin clima): pesan la recurrencia horaria y el día de la semana.
- Reentrenar: `python -m ml.entrenar_apagones && python -m ml.analisis_apagones`.

### API
| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/apagones/prediccion` | Probabilidad por hora del día siguiente, por distribuidora |
| GET | `/apagones/sectores?dias=30` | GeoJSON de sectores con reportes y riesgo |
| POST | `/apagones/reportes` | Guarda un reporte ciudadano |
| GET | `/apagones/reportes` | Lista reportes (por sector/días) |
| GET | `/apagones/historico?dias=30` | MWh no servidos reales por día |
| POST | `/apagones/sincronizar` | Trae del OC los días que falten |
| GET | `/apagones/modelo` | Métricas del modelo |

### Puesta en marcha (desarrollo)
```bash
docker compose up -d                       # PostGIS + Redis
python -m scripts.cargar_apagones          # tablas, 12 sectores de SDO e histórico real
python run_app.py                          # FastAPI :8000 + Streamlit :8501
```

### Limitaciones
Los datos del OC están agregados por distribuidora: los sectores heredan el riesgo de su distribuidora (los 12 de Santo Domingo Oeste son de EDESUR). Los reportes ciudadanos son el camino para bajar a escala de sector. Detalle completo en `docs/articulo/`.
