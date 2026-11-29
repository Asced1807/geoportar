import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { ColDef } from 'ag-grid-community'
import type { Robo as R } from '../api'
import { useApi } from '../hooks'
import { Tabla } from '../components/Tabla'
import { Aviso, Cargando, Chip, Datos, fmt, Kpi, Tarjeta, tooltipEstilo } from '../components/ui'

export default function Robo() {
  const { data } = useApi<R[]>('/ml/robo/ranking/todos')
  const [buscar, setBuscar] = useState('')
  const top = useMemo(() => data?.slice().sort((a, b) => b.score_riesgo - a.score_riesgo).slice(0, 15).map((r) => ({
    n: r.nombre, real: Math.round(r.consumo_real_kwh), declarado: Math.round(r.consumo_declarado_kwh),
  })), [data])
  const perdida = data?.reduce((s, r) => s + Math.max(0, r.consumo_real_kwh - r.consumo_declarado_kwh), 0)
  const cols: ColDef<R>[] = [
    { field: 'nivel_riesgo', headerName: 'Riesgo', maxWidth: 130, cellRenderer: (p: { value: string }) => <Chip nivel={p.value} /> },
    { field: 'nombre', headerName: 'Transformador', maxWidth: 160, cellClass: 'mono' },
    { field: 'sector', headerName: 'Sector' },
    { field: 'distribuidora', headerName: 'EDE', maxWidth: 110 },
    { field: 'total_abonados', headerName: 'Abonados', maxWidth: 120 },
    { field: 'consumo_real_kwh', headerName: 'Entregado (kWh)', valueFormatter: (p) => fmt(p.value) },
    { field: 'consumo_declarado_kwh', headerName: 'Facturado (kWh)', valueFormatter: (p) => fmt(p.value) },
    { field: 'diferencia_pct', headerName: 'Sin facturar', maxWidth: 140, valueFormatter: (p) => `${fmt(p.value, 1)} %`,
      cellStyle: (p) => ({ color: p.value > 30 ? '#fca5a5' : p.value > 15 ? '#fdba74' : '#e6ebf3', fontWeight: 600 }) },
    { field: 'anomaly_ratio_pct', headerName: 'Horas anómalas', maxWidth: 150, valueFormatter: (p) => `${fmt(p.value, 1)} %` },
    { field: 'score_riesgo', headerName: 'Puntuación', maxWidth: 130, sort: 'desc', valueFormatter: (p) => fmt(p.value, 1) },
  ]
  return (
    <>
      <Aviso tipo="info">
        Método: <b>balance de energía por transformador</b>. Se compara lo que entrega el transformador con la suma de lo que se factura a sus abonados (70 % de la puntuación) y se buscan horas de carga anómala, por ejemplo de madrugada, con IsolationForest (30 %).
        Una diferencia alta indica conexiones ilegales o medidores dañados. No señala a ninguna persona: indica dónde inspeccionar.
      </Aviso>
      <div className="rejilla r-4">
        <Kpi etiqueta="Riesgo alto" valor={fmt(data?.filter((r) => r.nivel_riesgo === 'ALTO').length)} color="#ef4444" />
        <Kpi etiqueta="Riesgo medio" valor={fmt(data?.filter((r) => r.nivel_riesgo === 'MEDIO').length)} color="#f97316" />
        <Kpi etiqueta="Energía sin facturar (30 días)" valor={`${fmt(perdida)} kWh`} color="#a855f7" />
        <Kpi etiqueta="Sin anomalías" valor={fmt(data?.filter((r) => r.nivel_riesgo === 'NORMAL').length)} color="#22c55e" />
      </div>
      <Tarjeta titulo="Transformadores analizados" cuerpo={false}
        der={<><Datos simulado /><input className="entrada" style={{ width: 220 }} placeholder="Buscar…" value={buscar} onChange={(e) => setBuscar(e.target.value)} /></>}>
        <Tabla filas={data} columnas={cols} alto={460} buscar={buscar} exportar="robo_energia" />
      </Tarjeta>
      <Tarjeta titulo="Entregado frente a facturado" sub="Los 15 transformadores con mayor puntuación">
        {!top ? <Cargando /> : (
          <ResponsiveContainer width="100%" height={320}>
            <BarChart data={top} margin={{ left: 0, right: 6 }}>
              <CartesianGrid stroke="#263247" vertical={false} />
              <XAxis dataKey="n" stroke="#6b7a91" fontSize={10.5} angle={-30} textAnchor="end" height={60} />
              <YAxis stroke="#6b7a91" fontSize={11} />
              <Tooltip {...tooltipEstilo} formatter={(v) => `${fmt(Number(v))} kWh`} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="real" name="Entregado por el transformador" fill="#a855f7" radius={[4, 4, 0, 0]} />
              <Bar dataKey="declarado" name="Facturado a los abonados" fill="#3b82f6" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        )}
      </Tarjeta>
    </>
  )
}
