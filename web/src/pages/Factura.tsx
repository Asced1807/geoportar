import { useMemo, useState } from 'react'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import { api, type Tarifa, type Verificacion } from '../api'
import { useApi } from '../hooks'
import { ICopiar } from '../components/Iconos'
import { Aviso, Cargando, Chip, Datos, fmt, Kpi, rd, Segmentado, Tarjeta, tooltipEstilo } from '../components/ui'

const PALETA = ['#f59e0b', '#3b82f6', '#22c55e', '#a855f7', '#ef4444', '#06b6d4', '#eab308', '#ec4899', '#64748b']
const INICIALES: Record<string, number> = { 'Nevera / refrigerador': 1, Televisor: 1, 'Bombillo LED': 6, Abanico: 2, 'Router / módem': 1 }

export default function Factura() {
  const { data: tarifa } = useApi<Tarifa>('/red/tarifa', 3600_000)
  const { data: resumen } = useApi<{ total: number; con_reclamo?: number; sobrecobro_total_rd?: number }>('/red/factura/resumen')
  const [ede, setEde] = useState('EDESUR')
  const [f, setF] = useState({ dias: 30, kwh: 350, monto: 3500, lectura: 'no_se', kwh_anterior: '', monto_anterior: '', sector: '' })
  const [cant, setCant] = useState<Record<string, { c: number; h: number }>>({})
  const [res, setRes] = useState<Verificacion | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [copiado, setCopiado] = useState(false)
  const set = (k: string, v: unknown) => setF((s) => ({ ...s, [k]: v }))

  const aparatos = useMemo(() => tarifa ? Object.entries(tarifa.aparatos).map(([n, a]) => ({
    n, kw: a.kw, ciclo: a.ciclo, c: cant[n]?.c ?? INICIALES[n] ?? 0, h: cant[n]?.h ?? a.horas,
  })) : [], [tarifa, cant])
  const kwhEstimado = aparatos.reduce((s, a) => s + a.kw * a.ciclo * a.h * a.c * f.dias, 0)

  const revisar = async () => {
    setErr(null)
    try {
      const r = await api.post<Verificacion>('/red/factura/verificar', {
        distribuidora: ede, sector: f.sector || null, dias: Number(f.dias), kwh: Number(f.kwh), monto: Number(f.monto), lectura: f.lectura,
        kwh_anterior: f.kwh_anterior ? Number(f.kwh_anterior) : null, monto_anterior: f.monto_anterior ? Number(f.monto_anterior) : null,
        aparatos: aparatos.filter((a) => a.c > 0).map((a) => ({ aparato: a.n, cantidad: a.c, horas: a.h })),
      })
      setRes(r)
      setTimeout(() => document.getElementById('resultado')?.scrollIntoView({ behavior: 'smooth' }), 50)
    } catch (e) { setErr((e as Error).message) }
  }
  const t = tarifa?.tarifas[ede]

  return (
    <>
      <div className="rejilla r-3">
        <Kpi etiqueta={`${ede}: 700 kWh`} valor={t ? rd(calc(700, t)) : '—'} sub="tarifa escalonada" />
        <Kpi etiqueta={`${ede}: 701 kWh`} valor={t ? rd(calc(701, t)) : '—'} color="#ef4444" sub={t ? `+${rd(calc(701, t) - calc(700, t))} por 1 kWh más` : ''} />
        <Kpi etiqueta="Facturas revisadas por la comunidad" valor={fmt(resumen?.total)} sub={resumen?.total ? `${resumen.con_reclamo} con motivo de reclamo · ${rd(resumen.sobrecobro_total_rd)} cobrados de más` : 'Sé el primero'} />
      </div>
      <Aviso tipo="alerta">
        <b>La trampa de los 701 kWh:</b> hasta 700 kWh se cobra por escalones, pero <b>desde 701 kWh se cobra TODO el consumo al precio más alto</b>.
        Por eso un ciclo de 35 días o una lectura estimada que luego se cobra acumulada pueden disparar la factura con el mismo consumo de siempre.
      </Aviso>

      <div className="rejilla r-2">
        <Tarjeta titulo="1. Tu factura" sub="Copia los datos de tu factura. No pedimos nombre, NIC ni dirección."
          der={<Segmentado valor={ede} onChange={setEde} opciones={['EDESUR', 'EDENORTE', 'EDEESTE'].map((e) => ({ v: e, t: e }))} />}>
          <div style={{ display: 'grid', gap: 12 }}>
            <div className="rejilla r-3">
              <div className="campo"><label>Días facturados</label><input type="number" min={1} max={120} className="entrada" value={f.dias} onChange={(e) => set('dias', Number(e.target.value))} /></div>
              <div className="campo"><label>kWh facturados</label><input type="number" min={0} className="entrada" value={f.kwh} onChange={(e) => set('kwh', Number(e.target.value))} /></div>
              <div className="campo"><label>Monto (RD$)</label><input type="number" min={0} className="entrada" value={f.monto} onChange={(e) => set('monto', Number(e.target.value))} /></div>
            </div>
            <div className="campo"><label>Tipo de lectura (lo dice la factura)</label>
              <Segmentado valor={f.lectura} onChange={(v) => set('lectura', v)} opciones={[{ v: 'no_se', t: 'No sé' }, { v: 'real', t: 'Real' }, { v: 'estimada', t: 'Estimada' }, { v: 'real_tras_estimada', t: 'Real tras estimadas' }]} />
            </div>
            <div className="rejilla r-2">
              <div className="campo"><label>kWh del mes anterior</label><input type="number" className="entrada" value={f.kwh_anterior} onChange={(e) => set('kwh_anterior', e.target.value)} placeholder="opcional" /></div>
              <div className="campo"><label>Monto del mes anterior</label><input type="number" className="entrada" value={f.monto_anterior} onChange={(e) => set('monto_anterior', e.target.value)} placeholder="opcional" /></div>
            </div>
            <div className="campo"><label>Sector</label><input className="entrada" value={f.sector} onChange={(e) => set('sector', e.target.value)} placeholder="opcional, para ver dónde hay más quejas" /></div>
            {t && <div className="muy-tenue" style={{ fontSize: 12 }}>Tarifa: {tarifa?.fuente}. Bloques {ede}: {t.bloques.map(([h, p], i) => `${i ? t.bloques[i - 1][0] + 1 : 0}–${h}: RD$${p}`).join(' · ')} · 701+: RD${t.plano_701} todo el consumo · cargo fijo RD${t.cargo_fijo}</div>}
          </div>
        </Tarjeta>
        <Tarjeta titulo="2. Tus aparatos" sub={`Consumo esperado en ${f.dias} días: ${fmt(kwhEstimado)} kWh`} cuerpo={false}>
          {!tarifa ? <div className="tarjeta-cuerpo"><Cargando /></div> : (
            <div style={{ maxHeight: 430, overflowY: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
                <thead><tr style={{ color: 'var(--texto-3)', textAlign: 'left', position: 'sticky', top: 0, background: 'var(--panel)' }}>
                  <th style={{ padding: '8px 16px' }}>Aparato</th><th>Cantidad</th><th>Horas/día</th><th style={{ textAlign: 'right', paddingRight: 16 }}>kWh</th></tr></thead>
                <tbody>{aparatos.map((a) => (
                  <tr key={a.n} style={{ borderTop: '1px solid var(--borde)', opacity: a.c ? 1 : 0.6 }}>
                    <td style={{ padding: '6px 16px' }}>{a.n}</td>
                    <td><input type="number" min={0} max={50} className="entrada" style={{ width: 70, padding: '5px 8px' }} value={a.c} onChange={(e) => setCant((s) => ({ ...s, [a.n]: { c: Number(e.target.value), h: a.h } }))} /></td>
                    <td><input type="number" min={0} max={24} step={0.5} className="entrada" style={{ width: 76, padding: '5px 8px' }} value={a.h} onChange={(e) => setCant((s) => ({ ...s, [a.n]: { c: a.c, h: Number(e.target.value) } }))} /></td>
                    <td style={{ textAlign: 'right', paddingRight: 16 }} className="mono">{fmt(a.kw * a.ciclo * a.h * a.c * f.dias)}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          )}
        </Tarjeta>
      </div>
      <div className="fila" style={{ justifyContent: 'flex-end' }}>
        <button className="boton primario" onClick={revisar} style={{ padding: '11px 22px', fontSize: 15 }}>Revisar mi factura</button>
      </div>
      {err && <Aviso tipo="error">{err}</Aviso>}

      {res && (
        <div id="resultado" style={{ display: 'grid', gap: 16 }}>
          <div className="rejilla r-3">
            <Kpi etiqueta="Según la tarifa oficial" valor={rd(res.monto_tarifa)} sub={`Tu factura: ${rd(f.monto)} (${f.monto - res.monto_tarifa >= 0 ? '+' : ''}${fmt(f.monto - res.monto_tarifa)})`}
              color={Math.abs(f.monto - res.monto_tarifa) > Math.max(50, res.monto_tarifa * 0.05) ? '#ef4444' : '#22c55e'} />
            <Kpi etiqueta="Consumo esperado por tus aparatos" valor={res.consumo_aparatos ? `${fmt(res.consumo_aparatos.kwh)} kWh` : '—'} sub={`te facturan ${fmt(f.kwh)} kWh`} />
            <Kpi etiqueta="Tu consumo llevado a 30 días" valor={`${fmt(res.kwh_equivalente_30_dias)} kWh`} sub={res.kwh_equivalente_30_dias <= 700 && f.kwh > 700 ? 'por debajo de 701: el ciclo largo te subió de bloque' : ' '} />
          </div>
          <div className="rejilla r-2-1">
            <Tarjeta titulo="Resultado" der={<Chip nivel={res.reclamar ? 'ALTO' : 'NORMAL'}>{res.reclamar ? 'Tienes motivo para reclamar' : 'La factura cuadra'}</Chip>}>
              <div style={{ display: 'grid', gap: 10 }}>
                {res.hallazgos.map((h) => (
                  <div key={h.titulo} style={{ display: 'grid', gap: 4, padding: 12, borderRadius: 10, border: '1px solid var(--borde)', background: 'var(--bg-2)' }}>
                    <div className="fila"><Chip nivel={h.nivel === 'INFO' ? 'NORMAL' : h.nivel}>{h.nivel === 'ALTO' ? 'Grave' : h.nivel === 'MEDIO' ? 'Atención' : 'Bien'}</Chip><b>{h.titulo}</b></div>
                    <span className="tenue" style={{ fontSize: 13 }}>{h.detalle}</span>
                  </div>
                ))}
              </div>
            </Tarjeta>
            <Tarjeta titulo="¿En qué se va tu consumo?">
              {!res.consumo_aparatos?.detalle.length ? <div className="vacio">Indica tus aparatos para verlo.</div> : (
                <ResponsiveContainer width="100%" height={280}>
                  <PieChart>
                    <Pie data={res.consumo_aparatos.detalle} dataKey="kwh_periodo" nameKey="aparato" innerRadius={60} outerRadius={105} paddingAngle={2}>
                      {res.consumo_aparatos.detalle.map((_, i) => <Cell key={i} fill={PALETA[i % PALETA.length]} stroke="#151c2a" />)}
                    </Pie>
                    <Tooltip {...tooltipEstilo} formatter={(v) => `${fmt(Number(v))} kWh`} />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </Tarjeta>
          </div>
          {res.carta_reclamo && (
            <Tarjeta titulo="Tu reclamo, listo para presentar" sub="En la oficina comercial de tu EDE o en Protecom (*462 o protecom.gob.do)"
              der={<button className="boton chico" onClick={() => { void navigator.clipboard.writeText(res.carta_reclamo!); setCopiado(true); setTimeout(() => setCopiado(false), 2000) }}><ICopiar size={14} /> {copiado ? 'Copiado' : 'Copiar'}</button>}>
              <pre className="carta">{res.carta_reclamo}</pre>
            </Tarjeta>
          )}
        </div>
      )}
      <div className="fila muy-tenue" style={{ fontSize: 12 }}><Datos /> Tarifa oficial de la SIE. El consumo por aparato es una estimación con potencias típicas: la placa de tu equipo manda.</div>
    </>
  )
}

function calc(kwh: number, t: Tarifa['tarifas'][string]) {
  if (kwh > 700) return kwh * t.plano_701 + t.cargo_fijo
  let e = 0, desde = 0
  for (const [hasta, p] of t.bloques) { e += Math.max(0, Math.min(kwh, hasta) - desde) * p; desde = hasta }
  return e + t.cargo_fijo
}
