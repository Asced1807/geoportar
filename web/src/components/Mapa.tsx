import * as maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { api, type GeoJSON } from '../api'

// Worker servido desde public/ (lo copia scripts/copiar-worker.mjs antes de dev y build).
maplibregl.setWorkerUrl(`${import.meta.env.BASE_URL}maplibre/maplibre-gl-worker.mjs`)
import { ICapas } from './Iconos'

// ── Mapas base reales ────────────────────────────────────────────────────────
export type Base = 'oscuro' | 'calles' | 'satelite'
const BASES: Record<Base, { tiles: string[]; attr: string; nombre: string }> = {
  // Mismas calles de OpenStreetMap, invertidas a modo oscuro con los filtros raster de MapLibre.
  oscuro: { tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], attr: '© colaboradores de OpenStreetMap', nombre: 'Oscuro' },
  calles: { tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], attr: '© colaboradores de OpenStreetMap', nombre: 'Calles' },
  satelite: {
    tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],
    attr: 'Imágenes © Esri, Maxar, Earthstar Geographics', nombre: 'Satélite',
  },
}

const ESTILO: maplibregl.StyleSpecification = {
  version: 8,
  glyphs: 'https://fonts.openmaptiles.org/{fontstack}/{range}.pbf',
  sources: Object.fromEntries(Object.entries(BASES).map(([k, b]) => [
    `base-${k}`, { type: 'raster', tiles: b.tiles, tileSize: 256, attribution: b.attr, maxzoom: 19 },
  ])) as maplibregl.StyleSpecification['sources'],
  layers: [
    { id: 'fondo', type: 'background', paint: { 'background-color': '#0b0f17' } },
    ...(Object.keys(BASES) as Base[]).map((k) => ({
      id: `base-${k}`, type: 'raster', source: `base-${k}`, layout: { visibility: k === 'oscuro' ? 'visible' : 'none' },
      paint: k === 'oscuro'
        ? { 'raster-brightness-min': 0.92, 'raster-brightness-max': 0.08, 'raster-saturation': -0.75, 'raster-hue-rotate': 200, 'raster-contrast': 0.1 }
        : {},
    })),
  ] as maplibregl.LayerSpecification[],
}

// ── Capas de referencia (tus capas del geoportal + red real de OSM) ──────────
export type CapaRef = 'regiones' | 'provincias' | 'municipios' | 'red_osm'
const NOMBRES_REF: Record<CapaRef, string> = {
  regiones: 'Regiones', provincias: 'Provincias', municipios: 'Municipios', red_osm: 'Red de transmisión (OSM)',
}
const ESTILO_REF: Record<Exclude<CapaRef, 'red_osm'>, { color: string; ancho: number }> = {
  regiones: { color: '#60a5fa', ancho: 2.2 }, provincias: { color: '#93c5fd', ancho: 1.4 }, municipios: { color: '#cbd5e1', ancho: 0.8 },
}
const geoCache = new Map<string, Promise<GeoJSON>>()
const cargarGeo = (ruta: string) => {
  if (!geoCache.has(ruta)) geoCache.set(ruta, api.get<GeoJSON>(ruta))
  return geoCache.get(ruta)!
}

async function asegurarRef(map: maplibregl.Map, capa: CapaRef, visible: boolean) {
  const id = `ref-${capa}`
  if (!map.getSource(id)) {
    if (!visible) return
    const datos = await cargarGeo(capa === 'red_osm' ? '/red/infra-osm' : `/mapa/${capa}`)
    if (map.getSource(id)) return
    map.addSource(id, { type: 'geojson', data: datos as never })
    const antes = map.getLayer('datos-inicio') ? 'datos-inicio' : undefined
    if (capa === 'red_osm') {
      map.addLayer({ id: `${id}-sub`, type: 'fill', source: id, filter: ['==', ['get', 'tipo'], 'substation'], paint: { 'fill-color': '#a855f7', 'fill-opacity': 0.55 } }, antes)
      map.addLayer({ id: `${id}-lin`, type: 'line', source: id, filter: ['==', ['geometry-type'], 'LineString'], paint: { 'line-color': '#ef4444', 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 1, 15, 3], 'line-opacity': 0.85 } }, antes)
      map.addLayer({ id: `${id}-tor`, type: 'circle', source: id, minzoom: 12, filter: ['==', ['get', 'tipo'], 'tower'], paint: { 'circle-radius': 2.2, 'circle-color': '#fca5a5' } }, antes)
    } else {
      const e = ESTILO_REF[capa]
      map.addLayer({ id: `${id}-borde`, type: 'line', source: id, paint: { 'line-color': e.color, 'line-width': e.ancho, 'line-opacity': 0.7 } }, antes)
      map.addLayer({ id: `${id}-txt`, type: 'symbol', source: id, minzoom: capa === 'municipios' ? 9 : capa === 'provincias' ? 7.5 : 6,
        layout: { 'text-field': ['get', 'nombre'], 'text-size': 11, 'text-font': ['Open Sans Regular'] },
        paint: { 'text-color': '#cbd5e1', 'text-halo-color': '#0b0f17', 'text-halo-width': 1.4 } }, antes)
    }
  }
  for (const l of map.getStyle().layers) if (l.id.startsWith(`${id}-`)) map.setLayoutProperty(l.id, 'visibility', visible ? 'visible' : 'none')
}

/** Crea o actualiza una fuente GeoJSON. */
export function ponerGeo(map: maplibregl.Map, id: string, data: unknown) {
  const s = map.getSource(id) as maplibregl.GeoJSONSource | undefined
  if (s) s.setData(data as never)
  else map.addSource(id, { type: 'geojson', data: data as never })
}

export function Mapa({ centro = [-70.2, 18.8], zoom = 7.3, refIniciales = [], alto = '100%', alListo, children, leyenda, controles, panelAbierto = true }: {
  centro?: [number, number]; zoom?: number; refIniciales?: CapaRef[]; alto?: number | string
  alListo?: (m: maplibregl.Map) => void; children?: ReactNode; leyenda?: ReactNode; controles?: ReactNode; panelAbierto?: boolean
}) {
  const div = useRef<HTMLDivElement>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const [base, setBase] = useState<Base>('oscuro')
  const [refs, setRefs] = useState<Set<CapaRef>>(new Set(refIniciales))
  const [listo, setListo] = useState(false)
  const [panel, setPanel] = useState(panelAbierto)

  useEffect(() => {
    const m = new maplibregl.Map({ container: div.current!, style: ESTILO, center: centro, zoom, attributionControl: { compact: true } })
    m.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), 'top-right')
    m.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-right')
    m.addControl(new maplibregl.FullscreenControl(), 'top-right')
    m.on('load', () => {
      // Marcador de orden: las capas de referencia van debajo de las de datos.
      m.addSource('vacio', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
      m.addLayer({ id: 'datos-inicio', type: 'circle', source: 'vacio' })
      mapRef.current = m
      setListo(true)
      alListo?.(m)
    })
    return () => { m.remove(); mapRef.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const m = mapRef.current
    if (!m || !listo) return
    for (const k of Object.keys(BASES)) m.setLayoutProperty(`base-${k}`, 'visibility', k === base ? 'visible' : 'none')
  }, [base, listo])

  useEffect(() => {
    const m = mapRef.current
    if (!m || !listo) return
    for (const c of Object.keys(NOMBRES_REF) as CapaRef[]) void asegurarRef(m, c, refs.has(c))
  }, [refs, listo])

  const alternar = (c: CapaRef) => setRefs((s) => { const n = new Set(s); if (n.has(c)) n.delete(c); else n.add(c); return n })

  return (
    <div className="mapa-cont" style={{ height: alto }}>
      <div ref={div} className="mapa" />
      {panel ? (
        <div className="mapa-panel capas">
          <div className="fila" style={{ justifyContent: 'space-between' }}>
            <b style={{ fontSize: 13 }}>Capas</b>
            <button className="boton chico" onClick={() => setPanel(false)} aria-label="Ocultar capas">Ocultar</button>
          </div>
          <h4>Mapa base</h4>
          <div className="segmentado" style={{ width: '100%' }}>
            {(Object.keys(BASES) as Base[]).map((b) => (
              <button key={b} style={{ flex: 1 }} className={b === base ? 'activo' : ''} onClick={() => setBase(b)}>{BASES[b].nombre}</button>
            ))}
          </div>
          {controles}
          <h4>Referencia</h4>
          {(Object.keys(NOMBRES_REF) as CapaRef[]).map((c) => (
            <label key={c}><input type="checkbox" checked={refs.has(c)} onChange={() => alternar(c)} />{NOMBRES_REF[c]}</label>
          ))}
        </div>
      ) : (
        <button className="mapa-panel boton" style={{ top: 12, left: 12 }} onClick={() => setPanel(true)}><ICapas size={16} /> Capas</button>
      )}
      {leyenda && <div className="mapa-panel leyenda">{leyenda}</div>}
      {children}
    </div>
  )
}
