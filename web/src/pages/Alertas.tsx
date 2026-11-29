import { useMemo, useState } from 'react'
import type { ColDef } from 'ag-grid-community'
import { api, type Alerta } from '../api'
import { invalidar, useApi } from '../hooks'
import { ICheck } from '../components/Iconos'
import { Tabla } from '../components/Tabla'
import { Aviso, Chip, Datos, fecha, Kpi, Segmentado, Tarjeta } from '../components/ui'

export default function Alertas() {
  const { data, recargar } = useApi<Alerta[]>('/alertas')
  const [tipo, setTipo] = useState<'TODAS' | 'SOBRECARGA' | 'ROBO'>('TODAS')
  const [buscar, setBuscar] = useState('')
  const [msg, setMsg] = useState<string | null>(null)
  const filas = useMemo(() => data?.filter((a) => tipo === 'TODAS' || a.tipo === tipo) ?? null, [data, tipo])

  const resolver = async (a: Alerta) => {
    await api.post(`/alertas/${a.id}/resolver`)
    invalidar('/alertas'); invalidar('/kpis'); setMsg(`Alerta de ${a.transformador_nombre} marcada como resuelta.`); recargar()
  }

  const cols: ColDef<Alerta>[] = [
    { field: 'nivel', headerName: 'Nivel', maxWidth: 140, cellRenderer: (p: { data: Alerta }) => <Chip nivel={p.data.tipo === 'ROBO' ? 'ROBO' : p.data.nivel}>{p.data.nivel === 'CRITICO' ? 'Crítico' : 'Advertencia'}</Chip> },
    { field: 'tipo', headerName: 'Tipo', maxWidth: 140, valueFormatter: (p) => p.value === 'ROBO' ? 'Sospecha de robo' : 'Sobrecarga' },
    { field: 'transformador_nombre', headerName: 'Transformador', maxWidth: 160, cellClass: 'mono' },
    { field: 'sector', headerName: 'Sector', maxWidth: 190 },
    { field: 'distribuidora', headerName: 'EDE', maxWidth: 120 },
    { field: 'descripcion', headerName: 'Descripción', flex: 3, minWidth: 320, tooltipField: 'descripcion' },
    { field: 'timestamp', headerName: 'Fecha', valueFormatter: (p) => fecha(p.value), sort: 'desc', maxWidth: 190 },
    { headerName: '', maxWidth: 130, sortable: false, filter: false, cellRenderer: (p: { data: Alerta }) => <button className="boton chico" onClick={(e) => { e.stopPropagation(); void resolver(p.data) }}><ICheck size={14} /> Resolver</button> },
  ]
  const n = (t: string) => data?.filter((a) => a.tipo === t).length ?? 0
  return (
    <>
      <div className="rejilla r-3">
        <Kpi etiqueta="Alertas activas" valor={data?.length ?? '—'} color="#f59e0b" />
        <Kpi etiqueta="Sobrecargas" valor={n('SOBRECARGA')} color="#ef4444" sub="carga ≥ 90 % de la capacidad" />
        <Kpi etiqueta="Sospechas de robo" valor={n('ROBO')} color="#a855f7" sub="energía entregada que nadie paga" />
      </div>
      {msg && <Aviso tipo="ok">{msg}</Aviso>}
      <Tarjeta titulo="Alertas" sub="Haz clic en «Resolver» cuando la cuadrilla atienda el caso" cuerpo={false}
        der={<>
          <Datos simulado />
          <input className="entrada" style={{ width: 220 }} placeholder="Buscar sector, código…" value={buscar} onChange={(e) => setBuscar(e.target.value)} />
          <Segmentado valor={tipo} onChange={setTipo} opciones={[{ v: 'TODAS', t: 'Todas' }, { v: 'SOBRECARGA', t: 'Sobrecarga' }, { v: 'ROBO', t: 'Robo' }]} />
        </>}>
        <Tabla filas={filas} columnas={cols} alto="calc(100vh - 330px)" buscar={buscar} exportar="alertas" />
      </Tarjeta>
    </>
  )
}
