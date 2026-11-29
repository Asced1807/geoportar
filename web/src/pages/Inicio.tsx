import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Alerta, Historico, Kpis, Prediccion, Robo, Sobrecarga } from '../api'
import { useApi } from '../hooks'
import { IAlerta, IApagon, IRobo, ISobrecarga } from '../components/Iconos'
import { Cargando, Chip, COLOR_DIST, COLOR_NIVEL, Datos, fecha, fmt, Kpi, Tarjeta, tooltipEstilo } from '../components/ui'

export default function Inicio() {
  const { data: pred } = useApi<Prediccion>('/apagones/prediccion')
  const { data: kpis } = useApi<Kpis>('/kpis')
  const { data: hist } = useApi<Historico[]>('/apagones/historico?dias=60')
  const { data: alertas } = useApi<Alerta[]>('/alertas')
  const { data: robo } = useApi<Robo[]>('/ml/robo/ranking/todos')
  const { data: sob } = useApi<Sobrecarga[]>('/ml/sobrecarga/ranking/todos')

  const serie = hist ? Object.values(hist.reduce<Record<string, Record<string, number | string>>>((acc, h) => {
    acc[h.dia] ??= { dia: h.dia.slice(5) }
    acc[h.dia][h.distribuidora] = h.mwh
    return acc
  }, {})) : null
  const yaSob = sob?.filter((s) => s.dias_hasta_sobrecarga === 0).length
  const pronto = sob?.filter((s) => s.dias_hasta_sobrecarga != null && s.dias_hasta_sobrecarga > 0 && s.dias_hasta_sobrecarga <= 30).length
  const roboAlto = robo?.filter((r) => r.nivel_riesgo === 'ALTO').length

  return (
    <>
      <Tarjeta titulo={pred ? `Riesgo de apagón para el ${fecha(pred.dia_objetivo, false)}` : 'Riesgo de apagón'}
        sub={pred ? `Modelo entrenado con datos horarios reales del OC-SENI hasta el ${fecha(pred.datos_reales_hasta, false)} · apagón = al menos ${pred.umbral_mw} MW sin servir` : undefined}
        der={<><Datos /><Link to="/apagones" className="boton chico">Ver detalle</Link></>}>
        {!pred ? <Cargando /> : (
          <div className="rejilla r-3">
            {Object.entries(pred.distribuidoras).map(([d, p]) => (
              <div key={d} className="tarjeta kpi" style={{ background: 'var(--bg-2)' }}>
                <div className="kpi-barra" style={{ background: COLOR_DIST[d] }} />
                <div className="fila" style={{ justifyContent: 'space-between' }}>
                  <b>{d}</b><Chip nivel={p.nivel_dia} />
                </div>
                <div className="kpi-valor" style={{ color: COLOR_NIVEL[p.nivel_dia] }}>{fmt(p.horas_esperadas_apagon, 1)} h</div>
                <div className="kpi-sub">horas esperadas con apagón · pico {fmt(p.prob_max * 100)} %</div>
              </div>
            ))}
          </div>
        )}
      </Tarjeta>

      <div className="rejilla r-4">
        <Kpi etiqueta="Transformadores" valor={fmt(kpis?.total_transformadores)} sub={kpis ? `${kpis.criticos} críticos · ${kpis.advertencias} en advertencia` : ' '} icono={<ISobrecarga size={15} />} />
        <Kpi etiqueta="Ya en sobrecarga" valor={fmt(yaSob)} sub={`${fmt(pronto)} más en los próximos 30 días`} color="#ef4444" icono={<ISobrecarga size={15} />} />
        <Kpi etiqueta="Alertas activas" valor={fmt(kpis?.alertas_activas)} sub={kpis ? `${kpis.alertas_robo_activas} por sospecha de robo` : ' '} color="#f97316" icono={<IAlerta size={15} />} />
        <Kpi etiqueta="Riesgo alto de robo" valor={fmt(roboAlto)} sub="transformadores con pérdida > 30 %" color="#a855f7" icono={<IRobo size={15} />} />
      </div>

      <div className="rejilla r-2-1">
        <Tarjeta titulo="Energía no servida, últimos 60 días" sub="MWh por día y distribuidora · Organismo Coordinador del SENI" der={<Datos />}>
          {!serie ? <Cargando /> : (
            <ResponsiveContainer width="100%" height={290}>
              <BarChart data={serie} margin={{ left: -10, right: 6 }}>
                <CartesianGrid stroke="#263247" vertical={false} />
                <XAxis dataKey="dia" stroke="#6b7a91" fontSize={11} interval={6} />
                <YAxis stroke="#6b7a91" fontSize={11} />
                <Tooltip {...tooltipEstilo} formatter={(v) => `${fmt(Number(v), 1)} MWh`} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                {['EDENORTE', 'EDESUR', 'EDEESTE'].map((d) => <Bar key={d} dataKey={d} stackId="a" fill={COLOR_DIST[d]} />)}
              </BarChart>
            </ResponsiveContainer>
          )}
        </Tarjeta>
        <Tarjeta titulo="Últimas alertas" der={<><Datos simulado /><Link to="/alertas" className="boton chico">Todas</Link></>} cuerpo={false}>
          <div style={{ maxHeight: 330, overflowY: 'auto' }}>
            {!alertas ? <div className="tarjeta-cuerpo"><Cargando /></div> : alertas.slice(0, 9).map((a) => (
              <div key={a.id} style={{ padding: '10px 18px', borderBottom: '1px solid var(--borde)', display: 'grid', gap: 3 }}>
                <div className="fila" style={{ justifyContent: 'space-between' }}>
                  <b className="mono" style={{ fontSize: 12.5 }}>{a.transformador_nombre}</b>
                  <Chip nivel={a.tipo === 'ROBO' ? 'ROBO' : a.nivel}>{a.tipo === 'ROBO' ? 'Robo' : a.nivel === 'CRITICO' ? 'Crítico' : 'Advertencia'}</Chip>
                </div>
                <div className="muy-tenue" style={{ fontSize: 12 }}>{a.sector} · {a.distribuidora}</div>
                <div className="tenue" style={{ fontSize: 12.5 }}>{a.descripcion}</div>
              </div>
            ))}
          </div>
        </Tarjeta>
      </div>

      <Tarjeta titulo="Qué puedes hacer aquí" cuerpo>
        <div className="rejilla r-4">
          {[
            { to: '/mapa', t: 'Ver la red en el mapa', d: 'Cada transformador con su carga, abonados y alertas.', i: <ISobrecarga /> },
            { to: '/apagones', t: 'Reportar un apagón', d: 'Ayuda a medir los cortes por sector, sin dar tus datos.', i: <IApagon /> },
            { to: '/zonas', t: 'Registrar una ampliación', d: 'Anota qué carga nueva obligó a cambiar un transformador.', i: <IAlerta /> },
            { to: '/factura', t: 'Revisar tu factura', d: 'Compárala con la tarifa oficial y genera tu reclamo.', i: <IRobo /> },
          ].map((x) => (
            <Link key={x.to} to={x.to} className="tarjeta kpi" style={{ background: 'var(--bg-2)' }}>
              <div style={{ color: 'var(--acento)' }}>{x.i}</div><b>{x.t}</b><span className="kpi-sub">{x.d}</span>
            </Link>
          ))}
        </div>
      </Tarjeta>
    </>
  )
}
