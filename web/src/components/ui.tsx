import type { ReactNode } from 'react'
import { IInfo } from './Iconos'

export const COLOR_DIST: Record<string, string> = { EDESUR: '#f97316', EDENORTE: '#3b82f6', EDEESTE: '#22c55e', ESTE: '#22c55e' }
export const COLOR_NIVEL: Record<string, string> = {
  ALTO: '#ef4444', CRITICO: '#ef4444', MEDIO: '#f97316', ADVERTENCIA: '#f97316', BAJO: '#eab308',
  NORMAL: '#22c55e', SIN_DATOS: '#64748b',
}
export const fmt = (n: number | null | undefined, dec = 0) =>
  n == null || Number.isNaN(n) ? '—' : n.toLocaleString('es-DO', { minimumFractionDigits: dec, maximumFractionDigits: dec })
export const rd = (n: number | null | undefined, dec = 0) => (n == null ? '—' : `RD$ ${fmt(n, dec)}`)
export const fecha = (s: string | null | undefined, hora = true) =>
  !s ? '—' : new Date(s).toLocaleString('es-DO', hora ? { dateStyle: 'medium', timeStyle: 'short' } : { dateStyle: 'medium' })

export function Tarjeta({ titulo, sub, der, children, cuerpo = true, className = '', style }: {
  titulo?: ReactNode; sub?: ReactNode; der?: ReactNode; children: ReactNode; cuerpo?: boolean; className?: string; style?: React.CSSProperties
}) {
  return (
    <section className={`tarjeta ${className}`} style={style}>
      {(titulo || der) && (
        <header className="tarjeta-cab">
          <div><h3>{titulo}</h3>{sub && <p>{sub}</p>}</div>
          {der && <div className="der">{der}</div>}
        </header>
      )}
      {cuerpo ? <div className="tarjeta-cuerpo">{children}</div> : children}
    </section>
  )
}

export function Kpi({ etiqueta, valor, sub, color, icono }: { etiqueta: ReactNode; valor: ReactNode; sub?: ReactNode; color?: string; icono?: ReactNode }) {
  return (
    <div className="tarjeta kpi">
      {color && <div className="kpi-barra" style={{ background: color }} />}
      <div className="kpi-etiqueta">{icono}{etiqueta}</div>
      <div className="kpi-valor" style={color ? { color } : undefined}>{valor}</div>
      {sub && <div className="kpi-sub">{sub}</div>}
    </div>
  )
}

export function Chip({ nivel, children }: { nivel: string; children?: ReactNode }) {
  return <span className={`chip n-${nivel}`}><span className="punto" />{children ?? nivel.replace('_', ' ')}</span>
}

export function Aviso({ tipo = 'info', children }: { tipo?: 'info' | 'alerta' | 'error' | 'ok'; children: ReactNode }) {
  return <div className={`aviso ${tipo}`}><IInfo size={17} /><div>{children}</div></div>
}

export function Esqueleto({ h = 18, w = '100%' }: { h?: number; w?: number | string }) {
  return <div className="esqueleto" style={{ height: h, width: w }} />
}

export function Cargando({ filas = 4 }: { filas?: number }) {
  return <div style={{ display: 'grid', gap: 10 }}>{Array.from({ length: filas }, (_, i) => <Esqueleto key={i} h={i ? 16 : 28} w={i ? `${90 - i * 12}%` : '40%'} />)}</div>
}

export function Medidor({ pct, max = 100 }: { pct: number; max?: number }) {
  const v = Math.min(100, (pct / max) * 100)
  const c = pct >= 100 ? '#ef4444' : pct >= 80 ? '#f97316' : pct >= 60 ? '#eab308' : '#22c55e'
  return <div className="medidor"><div style={{ width: `${v}%`, background: c }} /></div>
}

export function Segmentado<T extends string>({ valor, opciones, onChange }: { valor: T; opciones: { v: T; t: ReactNode }[]; onChange: (v: T) => void }) {
  return (
    <div className="segmentado">
      {opciones.map((o) => <button key={o.v} className={o.v === valor ? 'activo' : ''} onClick={() => onChange(o.v)}>{o.t}</button>)}
    </div>
  )
}

export function Datos({ simulado }: { simulado?: boolean }) {
  return simulado
    ? <span className="chip n-MEDIO" title="Las EDE no publican su red ni sus mediciones">Datos simulados</span>
    : <span className="chip n-OK" title="Datos públicos reales">Datos reales</span>
}

export const tooltipEstilo = {
  contentStyle: { background: '#151c2a', border: '1px solid #263247', borderRadius: 8, fontSize: 12.5 },
  labelStyle: { color: '#9aa8bd' },
  itemStyle: { color: '#e6ebf3' },
}
