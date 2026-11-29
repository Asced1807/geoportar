import { lazy, Suspense, useState, type ReactNode } from 'react'
import { NavLink, Route, Routes, useLocation } from 'react-router-dom'
import type { Kpis } from './api'
import { useApi } from './hooks'
import { IAlerta, IApagon, IFactura, IMapa, IMenu, IModelo, IPanel, IRayo, IRobo, ISobrecarga, IZonas } from './components/Iconos'
import { Cargando } from './components/ui'

const Inicio = lazy(() => import('./pages/Inicio'))
const MapaRed = lazy(() => import('./pages/MapaRed'))
const Apagones = lazy(() => import('./pages/Apagones'))
const Alertas = lazy(() => import('./pages/Alertas'))
const Robo = lazy(() => import('./pages/Robo'))
const Sobrecarga = lazy(() => import('./pages/Sobrecarga'))
const Zonas = lazy(() => import('./pages/Zonas'))
const Factura = lazy(() => import('./pages/Factura'))
const Modelo = lazy(() => import('./pages/Modelo'))

type Ruta = { ruta: string; nombre: string; icono: ReactNode; titulo: string; sub: string; el: ReactNode; lleno?: boolean; grupo: string }
const RUTAS: Ruta[] = [
  { grupo: 'General', ruta: '/', nombre: 'Panel', icono: <IPanel />, titulo: 'Panel general', sub: 'Estado de la red, riesgo de apagón y alertas de hoy', el: <Inicio /> },
  { grupo: 'General', ruta: '/mapa', nombre: 'Mapa de la red', icono: <IMapa />, titulo: 'Mapa de la red', sub: 'Transformadores, carga y consumo sobre el mapa real', el: <MapaRed />, lleno: true },
  { grupo: 'Apagones', ruta: '/apagones', nombre: 'Apagones', icono: <IApagon />, titulo: 'Apagones', sub: 'Predicción con datos reales del OC-SENI y reportes de los vecinos', el: <Apagones /> },
  { grupo: 'Red de distribución', ruta: '/alertas', nombre: 'Alertas', icono: <IAlerta />, titulo: 'Alertas activas', sub: 'Sobrecargas y sospechas de robo por transformador', el: <Alertas /> },
  { grupo: 'Red de distribución', ruta: '/sobrecarga', nombre: 'Sobrecarga', icono: <ISobrecarga />, titulo: 'Sobrecarga de transformadores', sub: 'Cuáles llegan a su límite y en cuántos días', el: <Sobrecarga /> },
  { grupo: 'Red de distribución', ruta: '/robo', nombre: 'Robo de energía', icono: <IRobo />, titulo: 'Robo de energía', sub: 'Energía entregada por el transformador frente a la facturada', el: <Robo /> },
  { grupo: 'Red de distribución', ruta: '/zonas', nombre: 'Zonas y ampliaciones', icono: <IZonas />, titulo: 'Zonas y ampliaciones', sub: 'Dónde se queda corta la red y por qué se amplía', el: <Zonas /> },
  { grupo: 'Clientes', ruta: '/factura', nombre: 'Factura transparente', icono: <IFactura />, titulo: 'Factura transparente', sub: 'Comprueba tu factura con la tarifa oficial y tus aparatos', el: <Factura /> },
  { grupo: 'Acerca de', ruta: '/modelo', nombre: 'Modelo y datos', icono: <IModelo />, titulo: 'Modelo y fuentes de datos', sub: 'Qué es real, qué es simulado y cómo se evaluó', el: <Modelo /> },
]

export default function App() {
  const [colapsada, setColapsada] = useState(false)
  const loc = useLocation()
  const actual = RUTAS.find((r) => r.ruta === loc.pathname) ?? RUTAS[0]
  const { data: kpis } = useApi<Kpis>('/kpis')
  const grupos = [...new Set(RUTAS.map((r) => r.grupo))]

  return (
    <div className={`app ${colapsada ? 'colapsada' : ''}`}>
      <aside className="lateral">
        <div className="marca">
          <div className="marca-logo"><IRayo size={19} /></div>
          <div><b>Geoportar</b><small>Red eléctrica y apagones · RD</small></div>
        </div>
        {grupos.map((g) => (
          <div key={g}>
            <div className="nav-grupo">{g}</div>
            {RUTAS.filter((r) => r.grupo === g).map((r) => (
              <NavLink key={r.ruta} to={r.ruta} end className={({ isActive }) => `nav-item ${isActive ? 'activo' : ''}`} title={r.nombre}>
                {r.icono}<span>{r.nombre}</span>
                {r.ruta === '/alertas' && kpis?.alertas_activas ? <em className="nav-badge">{kpis.alertas_activas}</em> : null}
              </NavLink>
            ))}
          </div>
        ))}
        <div className="pie-lateral">
          Datos reales: OC-SENI, Open-Meteo, OpenStreetMap, tarifa SIE.<br />
          Red de distribución: simulada.<br />© 2026 Elvin Coronado Reyes · BSD-2 (FreeBSD)
        </div>
      </aside>
      <main className="principal">
        <header className="cabecera">
          <button className="boton chico" onClick={() => setColapsada((c) => !c)} aria-label="Menú"><IMenu size={17} /></button>
          <div><h1>{actual.titulo}</h1><p>{actual.sub}</p></div>
        </header>
        <div className={`contenido ${actual.lleno ? 'lleno' : ''}`}>
          <Suspense fallback={<div className="contenido"><Cargando filas={6} /></div>}>
            <Routes>
              {RUTAS.map((r) => <Route key={r.ruta} path={r.ruta} element={r.el} />)}
              <Route path="*" element={<Inicio />} />
            </Routes>
          </Suspense>
        </div>
      </main>
    </div>
  )
}
