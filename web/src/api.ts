// Cliente mínimo de la API de Geoportar (FastAPI). Todas las rutas pasan por el proxy /api.
const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? '/api'

export class ApiError extends Error {
  status: number
  constructor(status: number, msg: string) { super(msg); this.status = status }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  })
  if (!r.ok) {
    let msg = r.statusText
    try {
      const j = await r.json()
      msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail ?? j)
    } catch { /* sin cuerpo JSON */ }
    throw new ApiError(r.status, msg)
  }
  return r.json() as Promise<T>
}

export const api = {
  get: <T,>(p: string) => req<T>(p),
  post: <T,>(p: string, body?: unknown) => req<T>(p, { method: 'POST', body: body ? JSON.stringify(body) : undefined }),
}

// ── Tipos de la API ──────────────────────────────────────────────────────────
export type Nivel = 'ALTO' | 'MEDIO' | 'BAJO' | 'NORMAL' | 'SIN_DATOS'
export type Distribuidora = 'EDESUR' | 'EDENORTE' | 'EDEESTE'

export interface Transformador {
  id: number; nombre: string; lat: number; lon: number; capacidad_kva: number
  distribuidora: string; sector: string; estado: string; carga_actual_kva: number; carga_pct: number
  color: string; estado_carga: string; alertas_activas: number; ultima_lectura: string; usuarios_activos: number
  voltaje_primario?: string; voltaje_secundario?: string
}
export interface TransformadorDetalle extends Transformador {
  abonados: { id: number; nombre: string; nic: string; consumo_mensual_kwh: number; activo: boolean }[]
  alertas: { id: number; tipo: string; nivel: string; descripcion: string; timestamp: string }[]
}
export interface Lectura { timestamp: string; carga_actual_kva: number; usuarios_activos: number }
export interface Alerta {
  id: number; transformador_id: number; transformador_nombre: string; distribuidora: string; sector: string
  tipo: string; nivel: string; descripcion: string; timestamp: string; resuelta: boolean
}
export interface Kpis {
  total_transformadores: number; criticos: number; advertencias: number; normales: number
  sin_datos: number; alertas_activas: number; alertas_robo_activas: number
}
export interface Robo {
  transformador_id: number; nombre: string; sector: string; distribuidora: string; total_abonados: number
  consumo_real_kwh: number; consumo_declarado_kwh: number; diferencia_pct: number
  anomaly_ratio_pct: number; score_riesgo: number; nivel_riesgo: string; periodo_horas: number
}
export interface Sobrecarga {
  transformador_id: number; nombre: string; distribuidora: string; sector: string; capacidad_kva: number
  carga_actual_pct: number; umbral_critico_kva: number; dias_hasta_sobrecarga: number | null
  riesgo_inminente: boolean
  proyeccion_30d: { dia_futuro: number; carga_kva: number; carga_pct: number }[]
  historico: { dia: number; carga_kva: number; carga_pct: number }[]
}
export interface PrediccionDist {
  horas: { hora: number; prob: number; nivel?: string }[]
  prob_max: number; horas_riesgo_alto: number; horas_esperadas_apagon: number; nivel_dia: Nivel
}
export interface Prediccion {
  dia_objetivo: string; datos_reales_hasta: string; clima_pronostico: boolean; umbral_mw: number
  modelo: { entrenado: string; metricas_test: Record<string, number> }
  distribuidoras: Record<string, PrediccionDist>
}
export interface Historico {
  dia: string; distribuidora: string; mwh: number; generacion: number; mantenimiento: number
  transmision: number; distribucion: number
}
export interface Zona {
  sector: string; distribuidora: string; transformadores: number; kva_instalados: number; kva_pico: number
  saturados: number; en_riesgo: number; ampliaciones: number; lat: number; lon: number; utilizacion_pct: number | null
}
export interface Reporte {
  id: number; sector: string; inicio: string; fin: string | null; duracion_h: number | null
  programado: boolean; fuente: string
  infraestructura: { postes: boolean; cables: boolean; transformador: boolean; irregulares: boolean }
}
export interface Tarifa {
  fuente: string
  tarifas: Record<string, { bloques: [number, number][]; plano_701: number; cargo_fijo: number }>
  aparatos: Record<string, { kw: number; ciclo: number; horas: number }>
}
export interface Hallazgo { nivel: 'ALTO' | 'MEDIO' | 'INFO'; titulo: string; detalle: string }
export interface Verificacion {
  monto_tarifa: number; kwh_equivalente_30_dias: number; costo_700: number; costo_701: number
  consumo_aparatos: { kwh: number; dias: number; detalle: { aparato: string; cantidad: number; horas_dia: number; kwh_periodo: number }[] } | null
  reclamar: boolean; carta_reclamo: string | null; hallazgos: Hallazgo[]; fuente_tarifa: string
}
export type GeoJSON = { type: 'FeatureCollection'; features: { type: 'Feature'; geometry: unknown; properties: Record<string, unknown> }[] }
