import { useMemo, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { ColDef } from 'ag-grid-community'
import type { Sobrecarga as S } from '../api'
import { useApi } from '../hooks'
import { Tabla } from '../components/Tabla'
import { Cargando, Chip, Datos, fmt, Kpi, Medidor, Tarjeta, tooltipEstilo } from '../components/ui'

const estado = (d: number | null) => d === 0 ? ['SATURADO', 'Ya en sobrecarga'] : d != null && d <= 30 ? ['ALTO', `En ${d} días`] : d != null && d <= 60 ? ['MEDIO', `En ${d} días`] : ['NORMAL', 'Estable']

export default function Sobrecarga() {
  const { data } = useApi<S[]>('/ml/sobrecarga/ranking/todos')
  const [sel, setSel] = useState<S | null>(null)
  const [buscar, setBuscar] = useState('')
  const filas = useMemo(() => data ? [...data].sort((a, b) => (a.dias_hasta_sobrecarga ?? 999) - (b.dias_hasta_sobrecarga ?? 999) || b.carga_actual_pct - a.carga_actual_pct) : null, [data])
  const actual = sel ?? filas?.[0] ?? null

  const serie = useMemo(() => actual ? [
    ...actual.historico.map((h) => ({ dia: h.dia - actual.historico.length + 1, real: h.carga_pct })),
    ...actual.proyeccion_30d.map((p) => ({ dia: p.dia_futuro, proy: p.carga_pct })),
  ] : null, [actual])

  const cols: ColDef<S>[] = [
    { headerName: 'Estado', maxWidth: 170, valueGetter: (p) => estado(p.data?.dias_hasta_sobrecarga ?? null)[1],
      cellRenderer: (p: { data: S }) => { const [n, t] = estado(p.data.dias_hasta_sobrecarga); return <Chip nivel={n}>{t}</Chip> } },
    { field: 'nombre', headerName: 'Transformador', maxWidth: 160, cellClass: 'mono' },
    { field: 'sector', headerName: 'Sector' },
    { field: 'distribuidora', headerName: 'EDE', maxWidth: 120 },
    { field: 'capacidad_kva', headerName: 'Capacidad', maxWidth: 130, valueFormatter: (p) => `${p.value} kVA` },
    { field: 'carga_actual_pct', headerName: 'Carga actual', minWidth: 200,
      cellRenderer: (p: { value: number }) => <div style={{ display: 'grid', gridTemplateColumns: '1fr 52px', gap: 8, alignItems: 'center', height: '100%' }}><Medidor pct={p.value} max={110} /><b>{fmt(p.value, 1)} %</b></div> },
    { field: 'dias_hasta_sobrecarga', headerName: 'Días hasta 90 %', maxWidth: 160, valueFormatter: (p) => p.value === 0 ? 'ya superado' : p.value == null ? '—' : String(p.value) },
  ]
  const ya = data?.filter((d) => d.dias_hasta_sobrecarga === 0).length
  const pronto = data?.filter((d) => d.dias_hasta_sobrecarga != null && d.dias_hasta_sobrecarga > 0 && d.dias_hasta_sobrecarga <= 30).length
  const prox = data?.filter((d) => d.dias_hasta_sobrecarga != null && d.dias_hasta_sobrecarga > 30).length
  return (
    <>
      <div className="rejilla r-4">
        <Kpi etiqueta="Ya en sobrecarga" valor={fmt(ya)} color="#ef4444" sub="≥ 90 % en 3 de los últimos 7 días" />
        <Kpi etiqueta="Llegan al límite en ≤ 30 días" valor={fmt(pronto)} color="#f97316" />
        <Kpi etiqueta="En 31–60 días" valor={fmt(prox)} color="#eab308" />
        <Kpi etiqueta="Carga media de la red" valor={data ? `${fmt(data.reduce((s, d) => s + d.carga_actual_pct, 0) / data.length, 1)} %` : '—'} />
      </div>
      <Tarjeta titulo="Ranking de riesgo" sub="Clic en una fila para ver su proyección abajo" cuerpo={false}
        der={<><Datos simulado /><input className="entrada" style={{ width: 220 }} placeholder="Buscar…" value={buscar} onChange={(e) => setBuscar(e.target.value)} /></>}>
        <Tabla filas={filas} columnas={cols} alto={430} onFila={setSel} buscar={buscar} exportar="sobrecarga" />
      </Tarjeta>
      <Tarjeta titulo={actual ? <span><span className="mono">{actual.nombre}</span> · {actual.sector}</span> : 'Proyección'}
        sub="Pico diario de carga de los últimos 30 días y tendencia lineal de los próximos 30"
        der={actual && <Chip nivel={estado(actual.dias_hasta_sobrecarga)[0]}>{estado(actual.dias_hasta_sobrecarga)[1]}</Chip>}>
        {!serie ? <Cargando /> : (
          <ResponsiveContainer width="100%" height={320}>
            <LineChart data={serie} margin={{ left: -10, right: 30 }}>
              <CartesianGrid stroke="#263247" vertical={false} />
              <XAxis dataKey="dia" stroke="#6b7a91" fontSize={11} type="number" domain={['dataMin', 'dataMax']} tickFormatter={(d) => d <= 0 ? `${d} d` : `+${d} d`} />
              <YAxis stroke="#6b7a91" fontSize={11} domain={[0, (max: number) => Math.max(120, Math.ceil(max / 20) * 20)]} unit=" %" allowDecimals={false} />
              <ReferenceLine x={0} stroke="#64748b" label={{ value: 'Hoy', fill: '#9aa8bd', fontSize: 11, position: 'top' }} />
              <ReferenceLine y={100} stroke="#ef4444" strokeDasharray="4 4" label={{ value: 'Capacidad', fill: '#ef4444', fontSize: 11, position: 'insideTopRight' }} />
              <ReferenceLine y={90} stroke="#f97316" strokeDasharray="4 4" label={{ value: '90 %', fill: '#f97316', fontSize: 11, position: 'insideTopRight' }} />
              <Tooltip {...tooltipEstilo} labelFormatter={(d) => Number(d) <= 0 ? `Día ${d}` : `Dentro de ${d} días`} formatter={(v) => `${fmt(Number(v), 1)} %`} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line dataKey="real" name="Pico diario real" stroke="#3b82f6" strokeWidth={2} dot={{ r: 2 }} connectNulls={false} />
              <Line dataKey="proy" name="Proyección" stroke="#f59e0b" strokeWidth={2} strokeDasharray="6 4" dot={false} />
            </LineChart>
          </ResponsiveContainer>
        )}
      </Tarjeta>
    </>
  )
}
