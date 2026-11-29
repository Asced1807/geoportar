import type * as maplibregl from 'maplibre-gl'
import { useEffect, useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { ColDef } from 'ag-grid-community'
import { api, type Zona } from '../api'
import { invalidar, useApi } from '../hooks'
import { Mapa, ponerGeo } from '../components/Mapa'
import { Tabla } from '../components/Tabla'
import { Aviso, Cargando, Chip, Datos, fecha, fmt, Kpi, Tarjeta, tooltipEstilo } from '../components/ui'

interface Cambio { id: number; fecha: string; transformador: string; sector: string; estado: string; kva_antes: number; kva_nuevo: number; motivos: string[]; viviendas: number; negocios: number; carga_nueva_kw: number | null; averia: boolean; por: string }
const colorU = (u: number) => u >= 100 ? '#ef4444' : u >= 80 ? '#f97316' : u >= 60 ? '#eab308' : '#22c55e'

export default function Zonas() {
  const { data: zonas } = useApi<Zona[]>('/red/zonas')
  const { data: resumen, recargar: recRes } = useApi<{ motivo: string; casos: number; kva_agregados: number }[]>('/red/cambios/resumen')
  const { data: cambios, recargar: recCam } = useApi<Cambio[]>('/red/cambios')
  const [map, setMap] = useState<maplibregl.Map | null>(null)

  useEffect(() => {
    if (!map || !zonas) return
    ponerGeo(map, 'zonas', { type: 'FeatureCollection', features: zonas.map((z) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: [z.lon, z.lat] }, properties: { ...z, color: colorU(z.utilizacion_pct ?? 0) } })) })
    if (!map.getLayer('zonas')) {
      map.addLayer({ id: 'zonas', type: 'circle', source: 'zonas', paint: { 'circle-radius': ['+', 8, ['/', ['sqrt', ['get', 'kva_instalados']], 2.2]], 'circle-color': ['get', 'color'], 'circle-opacity': 0.75, 'circle-stroke-color': '#fff', 'circle-stroke-width': 1 } })
      map.addLayer({ id: 'zonas-txt', type: 'symbol', source: 'zonas', layout: { 'text-field': ['concat', ['get', 'sector'], '\n', ['to-string', ['round', ['get', 'utilizacion_pct']]], ' %'], 'text-size': 11, 'text-offset': [0, 2.2], 'text-font': ['Open Sans Regular'] }, paint: { 'text-color': '#e6ebf3', 'text-halo-color': '#0b0f17', 'text-halo-width': 1.4 } })
    }
  }, [map, zonas])

  const colsCambios: ColDef<Cambio>[] = [
    { field: 'fecha', headerName: 'Fecha', valueFormatter: (p) => fecha(p.value, false), sort: 'desc', maxWidth: 140 },
    { field: 'transformador', headerName: 'Transformador', maxWidth: 150, cellClass: 'mono' },
    { field: 'sector', headerName: 'Sector', maxWidth: 170 },
    { field: 'estado', headerName: 'Estado', maxWidth: 130, cellRenderer: (p: { value: string }) => <Chip nivel={p.value === 'REALIZADO' ? 'OK' : 'MEDIO'}>{p.value === 'REALIZADO' ? 'Realizado' : 'Solicitud'}</Chip> },
    { headerName: 'kVA', maxWidth: 130, valueGetter: (p) => `${p.data?.kva_antes} → ${p.data?.kva_nuevo}` },
    { field: 'motivos', headerName: 'Motivos', flex: 3, minWidth: 280, valueFormatter: (p) => (p.value as string[]).join(' · ') },
    { field: 'viviendas', headerName: 'Viviendas', maxWidth: 110 },
    { field: 'negocios', headerName: 'Negocios', maxWidth: 110 },
    { field: 'averia', headerName: 'Tras avería', maxWidth: 120, valueFormatter: (p) => p.value ? 'Sí' : 'No' },
    { field: 'por', headerName: 'Registró', maxWidth: 120 },
  ]
  const recargar = () => { invalidar('/red'); recRes(); recCam() }
  return (
    <>
      <div className="rejilla r-4">
        <Kpi etiqueta="Transformadores saturados" valor={fmt(zonas?.reduce((s, z) => s + z.saturados, 0))} color="#ef4444" sub="pico ≥ 100 % de su capacidad" />
        <Kpi etiqueta="En riesgo" valor={fmt(zonas?.reduce((s, z) => s + z.en_riesgo, 0))} color="#f97316" sub="pico entre 80 y 100 %" />
        <Kpi etiqueta="Ampliaciones registradas" valor={fmt(cambios?.length)} color="#3b82f6" />
        <Kpi etiqueta="kVA agregados por ampliaciones" valor={fmt(resumen?.reduce((s, r) => s + r.kva_agregados, 0))} />
      </div>
      <div className="rejilla r-2">
        <Tarjeta titulo="Saturación de la red por sector" sub="Pico de carga de 30 días frente a los kVA instalados" der={<Datos simulado />} cuerpo={false}>
          <div style={{ padding: 12 }}>
            <Mapa panelAbierto={false} alto={420} alListo={setMap} refIniciales={['provincias']}
              leyenda={<>{[[100, '≥ 100 %'], [80, '80–100 %'], [60, '60–80 %'], [0, '< 60 %']].map(([u, t]) => <div key={u} className="item"><span className="sw" style={{ background: colorU(Number(u)) }} />{t}</div>)}</>} />
          </div>
        </Tarjeta>
        <Tarjeta titulo="Sectores ordenados por saturación">
          {!zonas ? <Cargando /> : (
            <ResponsiveContainer width="100%" height={420}>
              <BarChart data={zonas.slice(0, 18)} layout="vertical" margin={{ left: 30, right: 20 }}>
                <CartesianGrid stroke="#263247" horizontal={false} />
                <XAxis type="number" stroke="#6b7a91" fontSize={11} domain={[0, 120]} unit=" %" />
                <YAxis type="category" dataKey="sector" stroke="#9aa8bd" fontSize={11.5} width={150} interval={0} />
                <ReferenceLine x={80} stroke="#f97316" strokeDasharray="4 4" />
                <ReferenceLine x={100} stroke="#ef4444" strokeDasharray="4 4" />
                <Tooltip {...tooltipEstilo} formatter={(v) => `${fmt(Number(v), 1)} %`} />
                <Bar dataKey="utilizacion_pct" name="Utilización en la punta" radius={[0, 4, 4, 0]}>
                  {zonas.slice(0, 18).map((z) => <Cell key={z.sector} fill={colorU(z.utilizacion_pct ?? 0)} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </Tarjeta>
      </div>
      <div className="rejilla r-1-2">
        <FormAmpliacion alGuardar={recargar} />
        <Tarjeta titulo="Qué está obligando a ampliar la red" sub="Casos por motivo (un caso puede tener varios motivos)">
          {!resumen ? <Cargando /> : (
            <ResponsiveContainer width="100%" height={470}>
              <BarChart data={resumen} layout="vertical" margin={{ left: 60, right: 20 }}>
                <CartesianGrid stroke="#263247" horizontal={false} />
                <XAxis type="number" stroke="#6b7a91" fontSize={11} allowDecimals={false} />
                <YAxis type="category" dataKey="motivo" stroke="#9aa8bd" fontSize={11.5} width={210} interval={0} />
                <Tooltip {...tooltipEstilo} formatter={(v, n) => n === 'kva_agregados' ? `${fmt(Number(v))} kVA` : v} />
                <Bar dataKey="casos" name="Casos" fill="#f59e0b" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </Tarjeta>
      </div>
      <Tarjeta titulo="Registro de ampliaciones" cuerpo={false}>
        <Tabla filas={cambios} columnas={colsCambios} alto={380} exportar="ampliaciones" />
      </Tarjeta>
    </>
  )
}

function FormAmpliacion({ alGuardar }: { alGuardar: () => void }) {
  const { data: trafos } = useApi<{ id: number; codigo: string; sector: string; kva: number }[]>('/red/transformadores')
  const { data: motivos } = useApi<string[]>('/red/motivos')
  const vacio = { transformador_id: '', estado: 'SOLICITUD', kva_nuevo: '75', motivos: [] as string[], nuevas_viviendas: 0, nuevos_negocios: 0, carga_nueva_kw: '', hubo_averia: false, registrado_por: 'tecnico', comentario: '' }
  const [f, setF] = useState(vacio)
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null)
  const set = (k: string, v: unknown) => setF((s) => ({ ...s, [k]: v }))
  const trafo = useMemo(() => trafos?.find((t) => String(t.id) === f.transformador_id), [trafos, f.transformador_id])
  const alternar = (m: string) => set('motivos', f.motivos.includes(m) ? f.motivos.filter((x) => x !== m) : [...f.motivos, m])

  const enviar = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!f.transformador_id || f.motivos.length === 0) { setMsg({ ok: false, t: 'Elige el transformador y al menos un motivo.' }); return }
    try {
      const r = await api.post<{ mensaje: string }>('/red/cambios', {
        transformador_id: Number(f.transformador_id), estado: f.estado, kva_nuevo: Number(f.kva_nuevo), motivos: f.motivos,
        nuevas_viviendas: Number(f.nuevas_viviendas), nuevos_negocios: Number(f.nuevos_negocios),
        carga_nueva_kw: f.carga_nueva_kw ? Number(f.carga_nueva_kw) : null, hubo_averia: f.hubo_averia,
        registrado_por: f.registrado_por, comentario: f.comentario || null,
      })
      setMsg({ ok: true, t: r.mensaje }); setF(vacio); alGuardar()
    } catch (err) { setMsg({ ok: false, t: (err as Error).message }) }
  }

  return (
    <Tarjeta titulo="¿Por qué se amplía este transformador?" sub="Registra qué carga nueva apareció: así se planifica la red antes de que se queme">
      <form onSubmit={enviar} style={{ display: 'grid', gap: 12 }}>
        <div className="campo"><label>Transformador</label>
          <select className="entrada" value={f.transformador_id} onChange={(e) => set('transformador_id', e.target.value)}>
            <option value="">Elige…</option>
            {trafos?.map((t) => <option key={t.id} value={t.id}>{t.codigo} · {t.sector} · {t.kva} kVA</option>)}
          </select>
          {trafo && <span className="ayuda">Capacidad actual: {trafo.kva} kVA</span>}
        </div>
        <div className="rejilla r-2">
          <div className="campo"><label>Estado</label>
            <select className="entrada" value={f.estado} onChange={(e) => set('estado', e.target.value)}><option value="SOLICITUD">Solicitud</option><option value="REALIZADO">Ya realizado</option></select>
          </div>
          <div className="campo"><label>Capacidad nueva</label>
            <select className="entrada" value={f.kva_nuevo} onChange={(e) => set('kva_nuevo', e.target.value)}>{[25, 37.5, 50, 75, 100, 167, 250, 333, 500].map((k) => <option key={k} value={k}>{k} kVA</option>)}</select>
          </div>
        </div>
        <div className="campo"><label>Motivo(s): qué carga nueva apareció</label>
          <div className="etiquetas">{motivos?.map((m) => <button type="button" key={m} className={`etiqueta-sel ${f.motivos.includes(m) ? 'on' : ''}`} onClick={() => alternar(m)}>{m}</button>)}</div>
        </div>
        <div className="rejilla r-3">
          <div className="campo"><label>Viviendas nuevas</label><input type="number" min={0} className="entrada" value={f.nuevas_viviendas} onChange={(e) => set('nuevas_viviendas', e.target.value)} /></div>
          <div className="campo"><label>Negocios nuevos</label><input type="number" min={0} className="entrada" value={f.nuevos_negocios} onChange={(e) => set('nuevos_negocios', e.target.value)} /></div>
          <div className="campo"><label>Carga nueva (kW)</label><input type="number" min={0} className="entrada" value={f.carga_nueva_kw} onChange={(e) => set('carga_nueva_kw', e.target.value)} placeholder="opcional" /></div>
        </div>
        <label className="check"><input type="checkbox" checked={f.hubo_averia} onChange={(e) => set('hubo_averia', e.target.checked)} />Se amplió después de una avería o quema por sobrecarga</label>
        <div className="campo"><label>Detalle</label><textarea className="entrada" maxLength={800} value={f.comentario} onChange={(e) => set('comentario', e.target.value)} placeholder="Ej.: casa de 1 nivel convertida en 6 apartamentos + farmacia en el primer piso" /></div>
        <div className="campo"><label>Registra</label>
          <select className="entrada" value={f.registrado_por} onChange={(e) => set('registrado_por', e.target.value)}><option value="tecnico">Técnico de la EDE</option><option value="ciudadano">Vecino</option></select>
        </div>
        {msg && <Aviso tipo={msg.ok ? 'ok' : 'error'}>{msg.t}</Aviso>}
        <button className="boton primario">Registrar ampliación</button>
      </form>
    </Tarjeta>
  )
}
