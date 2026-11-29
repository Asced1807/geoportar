import { useApi } from '../hooks'
import { Aviso, Cargando, Chip, fecha, fmt, Tarjeta } from '../components/ui'

interface Meta {
  entrenado: string; fuente_datos: string; umbral_mw: number; umbral_decision: number; features: string[]
  train: { desde: string; hasta: string; horas: number; tasa_apagon?: number }; test: { desde: string; hasta: string; horas: number; tasa_apagon?: number }
  metricas_test: Record<string, Record<string, number>>
}

export default function Modelo() {
  const { data: m } = useApi<Meta>('/apagones/modelo')
  const nombres: Record<string, string> = { auc_roc: 'AUC-ROC', auc_pr: 'AUC-PR', brier: 'Brier (↓)', precision: 'Precisión', recall: 'Exhaustividad', f1: 'F1' }
  const metodos = m ? Object.keys(m.metricas_test) : []
  const claves = m ? [...new Set(metodos.flatMap((k) => Object.keys(m.metricas_test[k])))] : []
  return (
    <>
      <div className="rejilla r-2">
        <Tarjeta titulo="Qué es real">
          <div style={{ display: 'grid', gap: 10 }}>
            {[
              ['Potencia no servida por hora, distribuidora y causa (2019–2026)', 'Organismo Coordinador del SENI'],
              ['Clima horario (reanálisis ERA5 y pronóstico)', 'Open-Meteo'],
              ['Mapas base, red de transmisión, torres y subestaciones', 'OpenStreetMap · CARTO · Esri'],
              ['Regiones, provincias y municipios', 'GEOJSON-RepublicaDominicana'],
              ['Sectores de Santo Domingo Oeste', 'Proyecto propio 2024'],
              ['Tarifa BTS-1 por bloques', 'SIE, resolución SIE-079-2026-TF'],
            ].map(([q, f]) => <div key={q} className="fila" style={{ justifyContent: 'space-between' }}><span>{q}</span><Chip nivel="OK">{f}</Chip></div>)}
          </div>
        </Tarjeta>
        <Tarjeta titulo="Qué es simulado y por qué">
          <div style={{ display: 'grid', gap: 10 }}>
            {['Transformadores, abonados y lecturas de carga', 'Alertas, robo de energía y sobrecarga', 'Ampliaciones y reportes marcados como «prueba»'].map((q) => (
              <div key={q} className="fila" style={{ justifyContent: 'space-between' }}><span>{q}</span><Chip nivel="MEDIO">Simulado</Chip></div>
            ))}
            <Aviso tipo="alerta">Las distribuidoras no publican el inventario de su red de distribución ni las mediciones de sus transformadores. Los módulos funcionan igual con datos reales: basta con cargarlos.</Aviso>
          </div>
        </Tarjeta>
      </div>
      <Tarjeta titulo="Modelo de predicción de apagones" sub={m ? `Entrenado el ${fecha(m.entrenado)} · ${m.features.length} variables · umbral de apagón ${m.umbral_mw} MW` : undefined}>
        {!m ? <Cargando /> : (
          <div style={{ display: 'grid', gap: 16 }}>
            <div className="rejilla r-2">
              <div className="tarjeta kpi" style={{ background: 'var(--bg-2)' }}><span className="kpi-etiqueta">Entrenamiento</span><b>{fecha(m.train.desde, false)} → {fecha(m.train.hasta, false)}</b><span className="kpi-sub">{fmt(m.train.horas)} horas reales</span></div>
              <div className="tarjeta kpi" style={{ background: 'var(--bg-2)' }}><span className="kpi-etiqueta">Prueba (meses que el modelo nunca vio)</span><b>{fecha(m.test.desde, false)} → {fecha(m.test.hasta, false)}</b><span className="kpi-sub">{fmt(m.test.horas)} horas reales</span></div>
            </div>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13.5 }}>
              <thead><tr style={{ color: 'var(--texto-3)', textAlign: 'left' }}><th style={{ padding: 8 }}>Métrica</th>{metodos.map((k) => <th key={k} style={{ padding: 8, textTransform: 'capitalize' }}>{k}</th>)}</tr></thead>
              <tbody>{claves.map((c) => (
                <tr key={c} style={{ borderTop: '1px solid var(--borde)' }}>
                  <td style={{ padding: 8 }}>{nombres[c] ?? c}</td>
                  {metodos.map((k) => <td key={k} className="mono" style={{ padding: 8, color: k === 'modelo' ? 'var(--acento-2)' : undefined }}>{m.metricas_test[k][c] != null ? fmt(m.metricas_test[k][c], 3) : '—'}</td>)}
                </tr>
              ))}</tbody>
            </table>
            <div className="muy-tenue" style={{ fontSize: 12.5 }}>
              Método: gradient boosting con variables de calendario, historial reciente (con al menos 24 h de antigüedad) y clima. Se compara con la climatología
              (frecuencia histórica por mes y hora) y con la persistencia (lo que pasó ayer a la misma hora). Detalles en el artículo «Apagones en la República Dominicana: evidencia horaria 2019–2026».
            </div>
          </div>
        )}
      </Tarjeta>
    </>
  )
}
