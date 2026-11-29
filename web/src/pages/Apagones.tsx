import type * as maplibregl from 'maplibre-gl'
import { useEffect, useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { ColDef } from 'ag-grid-community'
import { api, type GeoJSON, type Historico, type Prediccion, type Reporte } from '../api'
import { invalidar, useApi } from '../hooks'
import { IRecargar } from '../components/Iconos'
import { Mapa, ponerGeo } from '../components/Mapa'
import { Tabla } from '../components/Tabla'
import { Aviso, Cargando, Chip, COLOR_DIST, COLOR_NIVEL, Datos, fecha, fmt, Segmentado, Tarjeta, tooltipEstilo } from '../components/ui'

const CAUSAS = [
  { k: 'mantenimiento', n: 'Mantenimiento', c: '#3b82f6' },
  { k: 'distribucion', n: 'Distribución', c: '#f97316' },
  { k: 'transmision', n: 'Transmisión', c: '#a855f7' },
  { k: 'generacion', n: 'Generación', c: '#ef4444' },
] as const

export default function Apagones() {
  const { data: pred, error: errPred } = useApi<Prediccion>('/apagones/prediccion')
  const [dias, setDias] = useState<'7' | '30' | '90'>('30')
  const { data: sectores, recargar: recSect } = useApi<GeoJSON>(`/apagones/sectores?dias=${dias}`)
  const [diasHist, setDiasHist] = useState<'30' | '90' | '365'>('90')
  const { data: hist } = useApi<Historico[]>(`/apagones/historico?dias=${diasHist}`)
  const [dist, setDist] = useState('EDESUR')
  const [verPrueba, setVerPrueba] = useState(true)
  const { data: reportes, recargar: recRep } = useApi<Reporte[]>(`/apagones/reportes?dias=90&incluir_prueba=${verPrueba}`)
  const [map, setMap] = useState<maplibregl.Map | null>(null)
  const [sinc, setSinc] = useState<string | null>(null)

  const curva = useMemo(() => pred ? Array.from({ length: 24 }, (_, h) => ({
    hora: `${String(h).padStart(2, '0')}:00`,
    ...Object.fromEntries(Object.entries(pred.distribuidoras).map(([d, p]) => [d, Math.round((p.horas.find((x) => x.hora === h)?.prob ?? 0) * 100)])),
  })) : null, [pred])

  const causas = useMemo(() => hist ? Object.values(hist.filter((h) => h.distribuidora === dist).reduce<Record<string, Record<string, number | string>>>((acc, h) => {
    const sem = new Date(h.dia); sem.setDate(sem.getDate() - sem.getDay())
    const k = sem.toISOString().slice(0, 10)
    acc[k] ??= { semana: k.slice(5), mantenimiento: 0, distribucion: 0, transmision: 0, generacion: 0 }
    for (const c of CAUSAS) (acc[k][c.k] as number) += h[c.k]
    return acc
  }, {})) : null, [hist, dist])

  useEffect(() => {
    if (!map || !sectores) return
    ponerGeo(map, 'sectores', sectores)
    if (!map.getLayer('sectores-relleno')) {
      const color = ['match', ['get', 'riesgo_nivel'], 'ALTO', COLOR_NIVEL.ALTO, 'MEDIO', COLOR_NIVEL.MEDIO, 'BAJO', COLOR_NIVEL.BAJO, 'NORMAL', COLOR_NIVEL.NORMAL, COLOR_NIVEL.SIN_DATOS] as maplibregl.ExpressionSpecification
      map.addLayer({ id: 'sectores-relleno', type: 'fill', source: 'sectores', paint: { 'fill-color': color, 'fill-opacity': ['interpolate', ['linear'], ['get', 'reportes'], 0, 0.25, 10, 0.7] } })
      map.addLayer({ id: 'sectores-borde', type: 'line', source: 'sectores', paint: { 'line-color': '#f8fafc', 'line-width': 1.2, 'line-opacity': 0.8 } })
      map.addLayer({ id: 'sectores-txt', type: 'symbol', source: 'sectores', layout: { 'text-field': ['concat', ['get', 'nombre'], '\n', ['to-string', ['get', 'reportes']], ' reportes'], 'text-size': 11, 'text-font': ['Open Sans Regular'] }, paint: { 'text-color': '#fff', 'text-halo-color': '#000', 'text-halo-width': 1.5 } })
      map.on('mouseenter', 'sectores-relleno', () => { map.getCanvas().style.cursor = 'pointer' })
      map.on('mouseleave', 'sectores-relleno', () => { map.getCanvas().style.cursor = '' })
    }
  }, [map, sectores])

  const sincronizar = async () => {
    setSinc('Descargando del Organismo Coordinador…')
    try {
      const r = await api.post<Record<string, unknown>>('/apagones/sincronizar')
      invalidar('/apagones'); setSinc(`Sincronizado: ${JSON.stringify(r)}`)
    } catch (e) { setSinc(`Error: ${(e as Error).message}`) }
  }

  const colsRep: ColDef<Reporte>[] = [
    { field: 'sector', headerName: 'Sector', minWidth: 170 },
    { field: 'inicio', headerName: 'Inicio', valueFormatter: (p) => fecha(p.value), sort: 'desc', minWidth: 170 },
    { field: 'fin', headerName: 'Fin', valueFormatter: (p) => p.value ? fecha(p.value) : 'Sigue sin luz', minWidth: 170 },
    { field: 'duracion_h', headerName: 'Horas', valueFormatter: (p) => fmt(p.value, 1), maxWidth: 110 },
    { field: 'programado', headerName: 'Programado', valueFormatter: (p) => p.value ? 'Sí' : 'No', maxWidth: 130 },
    { headerName: 'Problemas visibles', minWidth: 220, valueGetter: (p) => {
      const i = p.data?.infraestructura; if (!i) return ''
      return [i.postes && 'postes', i.cables && 'cables', i.transformador && 'transformador', i.irregulares && 'conexiones irregulares'].filter(Boolean).join(', ') || '—'
    } },
    { field: 'fuente', headerName: 'Fuente', maxWidth: 120, cellRenderer: (p: { value: string }) => <Chip nivel={p.value === 'prueba' ? 'MEDIO' : 'OK'}>{p.value}</Chip> },
  ]

  return (
    <>
      <Tarjeta titulo={pred ? `Probabilidad de apagón hora a hora · ${fecha(pred.dia_objetivo, false)}` : 'Probabilidad de apagón hora a hora'}
        sub="Probabilidad de que la distribuidora tenga al menos 10 MW sin servir en cada hora. Solo usa información disponible el día anterior."
        der={<><Datos /><button className="boton chico" onClick={sincronizar}><IRecargar size={14} /> Sincronizar OC</button></>}>
        {sinc && <div style={{ marginBottom: 12 }}><Aviso tipo={sinc.startsWith('Error') ? 'error' : 'ok'}>{sinc}</Aviso></div>}
        {errPred && <Aviso tipo="error">No hay predicción: {errPred}</Aviso>}
        {!curva ? !errPred && <Cargando /> : (
          <div className="rejilla r-2-1">
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={curva} margin={{ left: -14, right: 10 }}>
                <CartesianGrid stroke="#263247" vertical={false} />
                <XAxis dataKey="hora" stroke="#6b7a91" fontSize={11} interval={2} />
                <YAxis stroke="#6b7a91" fontSize={11} domain={[0, 100]} unit=" %" />
                <ReferenceLine y={60} stroke="#ef4444" strokeDasharray="4 4" label={{ value: 'Alto', fill: '#ef4444', fontSize: 11, position: 'insideTopRight' }} />
                <ReferenceLine y={30} stroke="#f97316" strokeDasharray="4 4" label={{ value: 'Medio', fill: '#f97316', fontSize: 11, position: 'insideTopRight' }} />
                <Tooltip {...tooltipEstilo} formatter={(v) => `${v} %`} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                {Object.keys(pred!.distribuidoras).map((d) => <Line key={d} dataKey={d} stroke={COLOR_DIST[d]} strokeWidth={2.2} dot={false} />)}
              </LineChart>
            </ResponsiveContainer>
            <div style={{ display: 'grid', gap: 10, alignContent: 'start' }}>
              {Object.entries(pred!.distribuidoras).map(([d, p]) => (
                <div key={d} className="tarjeta" style={{ padding: 12, background: 'var(--bg-2)', borderLeft: `3px solid ${COLOR_DIST[d]}` }}>
                  <div className="fila" style={{ justifyContent: 'space-between' }}><b>{d}</b><Chip nivel={p.nivel_dia} /></div>
                  <div className="tenue" style={{ fontSize: 12.5, marginTop: 4 }}>
                    {fmt(p.horas_esperadas_apagon, 1)} h esperadas con apagón · {p.horas_riesgo_alto} h de riesgo alto · pico {fmt(p.prob_max * 100)} %
                  </div>
                </div>
              ))}
              <div className="muy-tenue" style={{ fontSize: 12 }}>
                Datos reales hasta el {fecha(pred!.datos_reales_hasta, false)}{pred!.clima_pronostico ? ' · con pronóstico del clima' : ' · sin pronóstico del clima'}.
              </div>
            </div>
          </div>
        )}
      </Tarjeta>

      <div className="rejilla r-2-1">
        <Tarjeta titulo="Sectores: riesgo y reportes de los vecinos" sub="Color = riesgo de hoy de su distribuidora · intensidad = cantidad de reportes"
          der={<Segmentado valor={dias} onChange={setDias} opciones={[{ v: '7', t: '7 d' }, { v: '30', t: '30 d' }, { v: '90', t: '90 d' }]} />} cuerpo={false}>
          <div style={{ padding: 12 }}>
            <Mapa panelAbierto={false} alto={430} centro={[-69.995, 18.472]} zoom={12} refIniciales={['red_osm']} alListo={setMap}
              leyenda={<>{(['ALTO', 'MEDIO', 'BAJO', 'NORMAL'] as const).map((n) => <div key={n} className="item"><span className="sw" style={{ background: COLOR_NIVEL[n] }} />{n}</div>)}</>} />
          </div>
        </Tarjeta>
        <FormReporte sectores={sectores} alGuardar={() => { invalidar('/apagones'); recSect(); recRep() }} />
      </div>

      <Tarjeta titulo="Energía no servida por causa" sub="MWh por semana · Organismo Coordinador del SENI"
        der={<>
          <Segmentado valor={dist} onChange={setDist} opciones={['EDESUR', 'EDEESTE', 'EDENORTE'].map((d) => ({ v: d, t: d }))} />
          <Segmentado valor={diasHist} onChange={setDiasHist} opciones={[{ v: '30', t: '30 d' }, { v: '90', t: '90 d' }, { v: '365', t: '1 año' }]} />
        </>}>
        {!causas ? <Cargando /> : (
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={causas} margin={{ left: -6, right: 6 }}>
              <CartesianGrid stroke="#263247" vertical={false} />
              <XAxis dataKey="semana" stroke="#6b7a91" fontSize={11} />
              <YAxis stroke="#6b7a91" fontSize={11} />
              <Tooltip {...tooltipEstilo} formatter={(v) => `${fmt(Number(v), 0)} MWh`} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              {CAUSAS.map((c) => <Bar key={c.k} dataKey={c.k} name={c.n} stackId="a" fill={c.c} />)}
            </BarChart>
          </ResponsiveContainer>
        )}
      </Tarjeta>

      <Tarjeta titulo="Reportes de apagón" sub="Últimos 90 días · sin nombres ni correos" cuerpo={false}
        der={<label className="fila tenue" style={{ fontSize: 13 }}><input type="checkbox" checked={verPrueba} onChange={(e) => setVerPrueba(e.target.checked)} /> Incluir reportes de prueba</label>}>
        <Tabla filas={reportes} columnas={colsRep} alto={380} exportar="reportes_apagon" />
      </Tarjeta>
    </>
  )
}

function FormReporte({ sectores, alGuardar }: { sectores: GeoJSON | null; alGuardar: () => void }) {
  const hoy = new Date()
  const local = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
  const [f, setF] = useState({ sector_id: '', inicio: local(new Date(hoy.getTime() - 3600_000)), fin: local(hoy), sigue: false, programado: false,
    postes_mal_estado: false, cables_colgando: false, transformador_danado: false, conexiones_irregulares: false, comentario: '' })
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null)
  const [enviando, setEnviando] = useState(false)
  const opciones = (sectores?.features ?? []).map((x) => ({ id: Number(x.properties.id), n: String(x.properties.nombre) })).sort((a, b) => a.n.localeCompare(b.n))
  const set = (k: string, v: unknown) => setF((s) => ({ ...s, [k]: v }))

  const enviar = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!f.sector_id) { setMsg({ ok: false, t: 'Elige el sector.' }); return }
    setEnviando(true); setMsg(null)
    try {
      const r = await api.post<{ mensaje: string }>('/apagones/reportes', {
        sector_id: Number(f.sector_id), inicio: f.inicio, fin: f.sigue ? null : f.fin, programado: f.programado,
        postes_mal_estado: f.postes_mal_estado, cables_colgando: f.cables_colgando, transformador_danado: f.transformador_danado,
        conexiones_irregulares: f.conexiones_irregulares, comentario: f.comentario || null,
      })
      setMsg({ ok: true, t: r.mensaje }); alGuardar()
    } catch (err) { setMsg({ ok: false, t: (err as Error).message }) } finally { setEnviando(false) }
  }

  return (
    <Tarjeta titulo="Reportar un apagón" sub="Anónimo: no pedimos nombre, teléfono ni correo">
      <form onSubmit={enviar} style={{ display: 'grid', gap: 12 }}>
        <div className="campo"><label>Sector</label>
          <select className="entrada" value={f.sector_id} onChange={(e) => set('sector_id', e.target.value)}>
            <option value="">Elige tu sector…</option>{opciones.map((o) => <option key={o.id} value={o.id}>{o.n}</option>)}
          </select>
        </div>
        <div className="rejilla r-2">
          <div className="campo"><label>Se fue la luz</label><input type="datetime-local" className="entrada" value={f.inicio} onChange={(e) => set('inicio', e.target.value)} /></div>
          <div className="campo"><label>Volvió</label><input type="datetime-local" className="entrada" value={f.fin} disabled={f.sigue} onChange={(e) => set('fin', e.target.value)} /></div>
        </div>
        <div className="rejilla r-2">
          <label className="check"><input type="checkbox" checked={f.sigue} onChange={(e) => set('sigue', e.target.checked)} />Sigo sin luz</label>
          <label className="check"><input type="checkbox" checked={f.programado} onChange={(e) => set('programado', e.target.checked)} />Fue anunciado</label>
        </div>
        <div className="campo"><label>¿Qué ves en la zona?</label>
          <div className="rejilla r-2">
            {[['postes_mal_estado', 'Postes en mal estado'], ['cables_colgando', 'Cables colgando'], ['transformador_danado', 'Transformador dañado'], ['conexiones_irregulares', 'Conexiones irregulares']].map(([k, t]) => (
              <label key={k} className="check"><input type="checkbox" checked={f[k as keyof typeof f] as boolean} onChange={(e) => set(k, e.target.checked)} />{t}</label>
            ))}
          </div>
        </div>
        <div className="campo"><label>Comentario (opcional)</label><input className="entrada" maxLength={500} value={f.comentario} onChange={(e) => set('comentario', e.target.value)} placeholder="Ej.: explotó el transformador de la esquina" /></div>
        {msg && <Aviso tipo={msg.ok ? 'ok' : 'error'}>{msg.t}</Aviso>}
        <button className="boton primario" disabled={enviando}>{enviando ? 'Enviando…' : 'Enviar reporte'}</button>
      </form>
    </Tarjeta>
  )
}

