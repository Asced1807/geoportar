import type * as maplibregl from 'maplibre-gl'
import * as ml from 'maplibre-gl'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { type Lectura, type Transformador, type TransformadorDetalle } from '../api'
import { useApi } from '../hooks'
import { ICerrar } from '../components/Iconos'
import { Mapa, ponerGeo } from '../components/Mapa'
import { Cargando, Chip, Datos, fecha, fmt, Medidor, tooltipEstilo } from '../components/ui'

const COLOR_ESTADO: Record<string, string> = { CRITICO: '#ef4444', ADVERTENCIA: '#f97316', NORMAL: '#22c55e', SIN_DATOS: '#64748b' }

export default function MapaRed() {
  const { data: trafos } = useApi<Transformador[]>('/transformadores/mapa')
  const [map, setMap] = useState<maplibregl.Map | null>(null)
  const [sel, setSel] = useState<number | null>(null)
  const [filtroDist, setFiltroDist] = useState('Todas')
  const [modo, setModo] = useState<'puntos' | 'calor'>('puntos')
  const popup = useRef<ml.Popup | null>(null)

  const geo = useMemo(() => ({
    type: 'FeatureCollection',
    features: (trafos ?? []).filter((t) => filtroDist === 'Todas' || t.distribuidora === filtroDist).map((t) => ({
      type: 'Feature', geometry: { type: 'Point', coordinates: [t.lon, t.lat] },
      properties: { id: t.id, nombre: t.nombre, sector: t.sector, estado: t.estado_carga, carga: t.carga_pct, kva: t.capacidad_kva, alertas: t.alertas_activas, dist: t.distribuidora },
    })),
  }), [trafos, filtroDist])

  useEffect(() => {
    if (!map) return
    ponerGeo(map, 'trafos', geo)
    if (!map.getLayer('trafos-calor')) {
      map.addLayer({ id: 'trafos-calor', type: 'heatmap', source: 'trafos', maxzoom: 15,
        paint: { 'heatmap-weight': ['/', ['get', 'carga'], 100], 'heatmap-radius': ['interpolate', ['linear'], ['zoom'], 6, 25, 13, 50],
          'heatmap-intensity': 1.2, 'heatmap-opacity': 0.8,
          'heatmap-color': ['interpolate', ['linear'], ['heatmap-density'], 0, 'rgba(0,0,0,0)', 0.2, '#1d4ed8', 0.45, '#22c55e', 0.65, '#eab308', 0.85, '#f97316', 1, '#ef4444'] } })
      map.addLayer({ id: 'trafos-halo', type: 'circle', source: 'trafos', filter: ['==', ['get', 'estado'], 'CRITICO'],
        paint: { 'circle-radius': 16, 'circle-color': '#ef4444', 'circle-opacity': 0.18 } })
      map.addLayer({ id: 'trafos', type: 'circle', source: 'trafos', paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, ['+', 3, ['/', ['sqrt', ['get', 'kva']], 4]], 14, ['+', 7, ['/', ['sqrt', ['get', 'kva']], 2]]],
        'circle-color': ['match', ['get', 'estado'], 'CRITICO', COLOR_ESTADO.CRITICO, 'ADVERTENCIA', COLOR_ESTADO.ADVERTENCIA, 'NORMAL', COLOR_ESTADO.NORMAL, COLOR_ESTADO.SIN_DATOS],
        'circle-stroke-color': '#0b0f17', 'circle-stroke-width': 1.5 } })
      map.on('click', 'trafos', (e) => {
        const f = e.features?.[0]
        if (!f) return
        setSel(Number(f.properties.id))
        // Centra el punto en la parte visible (el panel de detalle ocupa la derecha).
        map.easeTo({ center: (f.geometry as unknown as { coordinates: [number, number] }).coordinates, zoom: Math.max(map.getZoom(), 12), padding: { right: 400 }, duration: 800 })
      })
      map.on('mouseenter', 'trafos', (e) => {
        map.getCanvas().style.cursor = 'pointer'
        const p = e.features?.[0]?.properties
        if (!p) return
        popup.current?.remove()
        popup.current = new ml.Popup({ closeButton: false, offset: 12 }).setLngLat(e.lngLat)
          .setHTML(`<b class="mono">${p.nombre}</b><br><span style="color:#9aa8bd">${p.sector} · ${p.dist}</span><br>Carga: <b>${Number(p.carga).toFixed(0)} %</b> de ${p.kva} kVA`).addTo(map)
      })
      map.on('mouseleave', 'trafos', () => { map.getCanvas().style.cursor = ''; popup.current?.remove() })
    }
  }, [map, geo])

  useEffect(() => {
    if (!map?.getLayer('trafos')) return
    map.setLayoutProperty('trafos-calor', 'visibility', modo === 'calor' ? 'visible' : 'none')
    for (const l of ['trafos', 'trafos-halo']) map.setPaintProperty(l, 'circle-opacity', modo === 'calor' ? 0.35 : l === 'trafos' ? 1 : 0.18)
  }, [map, modo, geo])

  const cuenta = (e: string) => trafos?.filter((t) => t.estado_carga === e).length ?? 0
  return (
    <div style={{ height: 'calc(100vh - 69px)', padding: 16 }}>
      <Mapa alto="100%" refIniciales={['provincias']} alListo={setMap}
        controles={<>
          <h4>Transformadores</h4>
          <div className="segmentado" style={{ width: '100%' }}>
            <button style={{ flex: 1 }} className={modo === 'puntos' ? 'activo' : ''} onClick={() => setModo('puntos')}>Puntos</button>
            <button style={{ flex: 1 }} className={modo === 'calor' ? 'activo' : ''} onClick={() => setModo('calor')}>Calor</button>
          </div>
          <select className="entrada" value={filtroDist} onChange={(e) => setFiltroDist(e.target.value)}>
            {['Todas', 'EDESUR', 'EDENORTE', 'ESTE'].map((d) => <option key={d}>{d}</option>)}
          </select>
        </>}
        leyenda={<>
          <b style={{ color: 'var(--texto)' }}>Carga del transformador</b>
          {[['CRITICO', 'Crítica (≥ 90 %)'], ['ADVERTENCIA', 'Advertencia (70–90 %)'], ['NORMAL', 'Normal (< 70 %)']].map(([k, t]) => (
            <div key={k} className="item"><span className="sw" style={{ background: COLOR_ESTADO[k] }} />{t} · {cuenta(k)}</div>
          ))}
          <div className="item muy-tenue">Tamaño = capacidad (kVA)</div>
          <div style={{ marginTop: 4 }}><Datos simulado /></div>
        </>}>
        {sel != null && <Detalle id={sel} cerrar={() => setSel(null)} />}
      </Mapa>
    </div>
  )
}

function Detalle({ id, cerrar }: { id: number; cerrar: () => void }) {
  const { data: t } = useApi<TransformadorDetalle>(`/transformadores/${id}`)
  const { data: lect } = useApi<Lectura[]>(`/transformadores/${id}/lecturas?ultimas_n=168`)
  const serie = lect?.map((l) => ({ t: l.timestamp, pct: t ? (l.carga_actual_kva / t.capacidad_kva) * 100 : 0 }))
  const consumoAbonados = t?.abonados.reduce((s, a) => s + a.consumo_mensual_kwh, 0) ?? 0
  return (
    <aside className="mapa-panel detalle-lateral">
      <div className="tarjeta-cab" style={{ position: 'sticky', top: 0, background: 'var(--panel)', zIndex: 1 }}>
        <div><h3 className="mono">{t?.nombre ?? '…'}</h3><p>{t ? `${t.sector} · ${t.distribuidora}` : ''}</p></div>
        <div className="der"><button className="boton chico" onClick={cerrar} aria-label="Cerrar"><ICerrar size={15} /></button></div>
      </div>
      {!t ? <div className="tarjeta-cuerpo"><Cargando /></div> : (
        <div className="tarjeta-cuerpo" style={{ display: 'grid', gap: 16 }}>
          <div>
            <div className="fila" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
              <span className="tenue">Carga actual</span>
              <b style={{ fontSize: 20 }}>{fmt(t.carga_pct, 1)} %</b>
            </div>
            <Medidor pct={t.carga_pct} max={110} />
            <div className="muy-tenue" style={{ fontSize: 12, marginTop: 6 }}>{fmt(t.carga_actual_kva, 1)} de {t.capacidad_kva} kVA · {t.voltaje_primario} / {t.voltaje_secundario}</div>
          </div>
          <div className="rejilla r-2">
            <div><div className="muy-tenue" style={{ fontSize: 12 }}>Abonados</div><b style={{ fontSize: 18 }}>{t.abonados.length}</b></div>
            <div><div className="muy-tenue" style={{ fontSize: 12 }}>Consumo facturado/mes</div><b style={{ fontSize: 18 }}>{fmt(consumoAbonados)} kWh</b></div>
          </div>
          <div>
            <div className="tenue" style={{ fontSize: 12.5, marginBottom: 6 }}>Carga de los últimos 7 días (%)</div>
            {!serie ? <Cargando filas={2} /> : (
              <ResponsiveContainer width="100%" height={150}>
                <AreaChart data={serie} margin={{ left: -24, right: 4 }}>
                  <defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#f59e0b" stopOpacity={0.5} /><stop offset="1" stopColor="#f59e0b" stopOpacity={0} /></linearGradient></defs>
                  <CartesianGrid stroke="#263247" vertical={false} />
                  <XAxis dataKey="t" hide /><YAxis stroke="#6b7a91" fontSize={10} domain={[0, 120]} />
                  <ReferenceLine y={90} stroke="#ef4444" strokeDasharray="4 4" />
                  <Tooltip {...tooltipEstilo} labelFormatter={(l) => fecha(String(l))} formatter={(v) => `${fmt(Number(v), 1)} %`} />
                  <Area dataKey="pct" stroke="#f59e0b" fill="url(#g)" strokeWidth={1.6} name="Carga" />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
          {t.alertas.length > 0 && (
            <div style={{ display: 'grid', gap: 8 }}>
              <div className="tenue" style={{ fontSize: 12.5 }}>Alertas activas</div>
              {t.alertas.map((a) => (
                <div key={a.id} style={{ display: 'grid', gap: 4, padding: 10, border: '1px solid var(--borde)', borderRadius: 9 }}>
                  <Chip nivel={a.tipo === 'ROBO' ? 'ROBO' : a.nivel}>{a.tipo} · {a.nivel}</Chip>
                  <span style={{ fontSize: 12.5 }}>{a.descripcion}</span>
                </div>
              ))}
            </div>
          )}
          <div>
            <div className="tenue" style={{ fontSize: 12.5, marginBottom: 6 }}>Abonados ({t.abonados.length})</div>
            <div style={{ display: 'grid', gap: 2, fontSize: 12.5 }}>
              {t.abonados.map((a) => (
                <div key={a.id} className="fila" style={{ justifyContent: 'space-between', padding: '5px 0', borderBottom: '1px solid var(--borde)' }}>
                  <span><span className="mono muy-tenue">{a.nic}</span> · {a.nombre}</span><b>{fmt(a.consumo_mensual_kwh)} kWh</b>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </aside>
  )
}
