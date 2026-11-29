"""
Datos simulados con escenarios realistas y detectables:

  ROBO_FUERTE     — el transformador entrega 40% más de lo que declaran los abonados.
                    Patrón anómalo: carga alta de madrugada (conexiones clandestinas).
  ROBO_MODERADO   — diferencia del 20% entre entrega real y consumo declarado.
  CRITICO_ESTABLE — opera al 95-105% de capacidad constantemente.
  CRITICO_CRECIENTE — carga que crece de 65% a 95% en 30 días (IsolationForest +
                    regresión detectan que colapsará en ~15 días).
  NORMAL          — operación sana, sin anomalías.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import random
from datetime import datetime, timedelta, timezone
import numpy as np
from geoalchemy2.elements import WKTElement
from sqlalchemy import text
from database import SessionLocal, engine
import models

models.Base.metadata.create_all(bind=engine)

random.seed(7)
np.random.seed(7)

# ── Zonas geográficas ──────────────────────────────────────────────────────────
ZONAS: dict[str, list[tuple]] = {
    "EDESUR": [
        ("Cristo Rey",          18.487, -69.927),
        ("Villa Juana",         18.464, -69.910),
        ("Naco",                18.480, -69.898),
        ("Los Alcarrizos",      18.520, -70.002),
        ("Villa Mella",         18.538, -69.920),
        ("Boca Chica",          18.453, -69.601),
        ("San Pedro de Macorís",18.452, -69.305),
        ("La Romana",           18.427, -68.970),
    ],
    "ESTE": [
        ("Higüey",              18.615, -68.707),
        ("Hato Mayor",          18.758, -69.258),
        ("El Seibo",            18.768, -69.042),
        ("Miches",              18.988, -69.047),
    ],
    "EDENORTE": [
        ("Santiago Centro",     19.451, -70.691),
        ("Villa Olga",          19.469, -70.723),
        ("Puerto Plata",        19.793, -70.688),
        ("La Vega",             19.220, -70.529),
        ("Moca",                19.393, -70.524),
        ("San Francisco de Macorís", 19.301, -70.252),
    ],
}

CAPACIDADES = [25.0, 37.5, 50.0, 75.0, 100.0, 167.0, 250.0]

# Factor de carga promedio real (perfil horario × mezcla semana/fin)
# Usado para que consumo_declarado refleje la fracción correcta del consumo real de lecturas
_AVG_PERFIL  = 0.696   # promedio de PERFIL_HORA
_AVG_FIN_SEM = (5 * 1.0 + 2 * 0.85) / 7   # ≈ 0.957

# Perfil horario base (multiplicador sobre carga pico)
PERFIL_HORA = {
    0: 0.35, 1: 0.30, 2: 0.28, 3: 0.27, 4: 0.28, 5: 0.32,
    6: 0.50, 7: 0.65, 8: 0.78, 9: 0.85, 10: 0.90, 11: 0.93,
    12: 0.95, 13: 0.97, 14: 1.00, 15: 0.99, 16: 0.98, 17: 0.96,
    18: 0.93, 19: 0.90, 20: 0.82, 21: 0.72, 22: 0.60, 23: 0.48,
}


def carga_horaria(hora: int, dia_sem: int, base_kva: float, ruido: float = 0.04) -> float:
    f_hora = PERFIL_HORA[hora]
    f_fin  = 0.85 if dia_sem >= 5 else 1.0
    r      = np.random.normal(1.0, ruido)
    return max(0.0, base_kva * f_hora * f_fin * r)


def generar_abonados(transformador_id: int, n: int, consumo_total_mensual: float) -> list[dict]:
    nombres = ["Residencial", "Comercial", "Taller", "Colmado", "Ferretería",
               "Farmacia", "Escuela", "Clínica", "Local", "Empresa",
               "Apartamento", "Casa", "Bomba de agua", "Lavandería", "Panadería"]
    fracciones = np.random.dirichlet(np.ones(n)) * consumo_total_mensual
    return [
        {
            "transformador_id": transformador_id,
            "nombre": f"{random.choice(nombres)} {random.randint(100, 999)}",
            "nic": f"NIC-{transformador_id:04d}-{i:03d}",
            "consumo_mensual_kwh": round(float(fracciones[i]), 2),
            "activo": True,
        }
        for i in range(n)
    ]


# ── Escenarios ─────────────────────────────────────────────────────────────────
# (tipo, cantidad, pico_base_pct, kva_crec_diario, factor_declarado, n_abonados)
#
#   pico_base_pct   : fracción de capacidad en hora pico (día 1)
#   kva_crec_diario : kVA extra que se suma cada día (tendencia de crecimiento)
#   factor_declarado: consumo que declaran abonados / consumo real del transformador
ESCENARIOS = [
    # ROBO — patrón: carga alta de madrugada + diferencia grande declarada/real
    ("robo_fuerte",      6, 0.65, 0.0,  0.58),  # 42% del consumo no declarado
    ("robo_moderado",    6, 0.58, 0.0,  0.80),  # 20% del consumo no declarado

    # SOBRECARGA ESTABLE — siempre al límite, sin tendencia
    ("critico_estable",  6, 0.97, 0.0,  0.95),

    # SOBRECARGA CRECIENTE — carga sube de 65% a 95% en 30 días
    # (el modelo predice el colapso en ~15 días a partir del último día)
    ("critico_creciente",6, 0.65, None, 0.95),  # None → se calcula por capacidad

    # NORMAL
    ("normal",          31, 0.42, 0.0,  0.97),
]


def main():
    db = SessionLocal()
    try:
        db.execute(text(
            "TRUNCATE TABLE alertas, lecturas_transformador, "
            "abonados, transformadores "
            "RESTART IDENTITY CASCADE"
        ))
        db.commit()
        print("Tablas limpiadas.\n")

        ahora   = datetime.now(timezone.utc).replace(tzinfo=None)
        inicio  = ahora - timedelta(days=30)
        trans_n = 1

        zonas_pool = [(dist, zona, lat, lon)
                      for dist, zonas in ZONAS.items()
                      for (zona, lat, lon) in zonas]
        random.shuffle(zonas_pool)
        zona_idx = 0

        for tipo, cantidad, pico_pct, kva_crec, factor_decl in ESCENARIOS:
            print(f"── Escenario: {tipo.upper()} ({cantidad} transformadores)")

            for _ in range(cantidad):
                dist, zona, lat_c, lon_c = zonas_pool[zona_idx % len(zonas_pool)]
                zona_idx += 1

                capacidad = random.choice(CAPACIDADES)
                lat = round(lat_c + np.random.uniform(-0.02, 0.02), 6)
                lon = round(lon_c + np.random.uniform(-0.02, 0.02), 6)

                # kVA de crecimiento diario: lleva carga de 65% a 95% en 30 días
                if kva_crec is None:
                    kva_crec = (0.95 - 0.65) * capacidad / 30.0

                base_kva_dia1 = capacidad * pico_pct

                trans = models.Transformador(
                    numero_serie    = f"TR-{dist[:3]}-{trans_n:04d}",
                    capacidad_kva   = capacidad,
                    latitud         = lat,
                    longitud        = lon,
                    geometria       = WKTElement(f"POINT({lon} {lat})", srid=4326),
                    voltaje_primario= "13.2 kV",
                    voltaje_secundario="120/240 V",
                    distribuidora   = dist,
                    sector          = zona,
                    estado          = "ACTIVO",
                )
                db.add(trans)
                db.flush()

                # ── Lecturas horarias 30 días ────────────────────────────────
                lecturas_batch = []
                ts = inicio
                max_carga_24h = 0.0

                while ts <= ahora:
                    dia_num = (ts - inicio).days
                    base_kva_hoy = base_kva_dia1 + kva_crec * dia_num

                    carga = carga_horaria(ts.hour, ts.weekday(), base_kva_hoy)

                    # Robo: añade carga clandestina de madrugada (conexiones ilegales
                    # activas cuando baja la guardia de la distribuidora)
                    if tipo == "robo_fuerte" and 1 <= ts.hour <= 4:
                        carga += base_kva_hoy * np.random.uniform(0.30, 0.50)
                    if tipo == "robo_moderado" and 2 <= ts.hour <= 4:
                        carga += base_kva_hoy * np.random.uniform(0.15, 0.25)

                    carga = min(round(carga, 3), capacidad * 1.15)

                    lecturas_batch.append(models.LecturaTransformador(
                        transformador_id = trans.id,
                        timestamp        = ts,
                        carga_actual_kva = carga,
                        usuarios_activos = random.randint(4, 18),
                    ))

                    if (ahora - ts).total_seconds() <= 86400:
                        max_carga_24h = max(max_carga_24h, carga)

                    ts += timedelta(hours=1)

                db.add_all(lecturas_batch)

                # ── Abonados ─────────────────────────────────────────────────
                # Consumo real estimado basado en el perfil horario promedio
                # (así el factor_declarado refleja la proporción correcta vs lecturas reales)
                n_horas = int((ahora - inicio).total_seconds() / 3600)
                consumo_real_estimado_kwh = (
                    base_kva_dia1 * _AVG_PERFIL * _AVG_FIN_SEM * 0.85 * n_horas
                )
                consumo_declarado_mes = consumo_real_estimado_kwh * factor_decl
                n_abonados = random.randint(5, 16)
                for a in generar_abonados(trans.id, n_abonados, consumo_declarado_mes):
                    db.add(models.Abonado(**a))

                # ── Alertas ──────────────────────────────────────────────────
                carga_pct_max = (max_carga_24h / capacidad) * 100

                if tipo in ("critico_estable", "critico_creciente"):
                    db.add(models.Alerta(
                        transformador_id = trans.id,
                        tipo   = "SOBRECARGA",
                        nivel  = "CRITICO" if carga_pct_max >= 100 else "ADVERTENCIA",
                        descripcion = (
                            f"Carga máxima de las últimas 24h: {carga_pct_max:.1f}% "
                            f"({max_carga_24h:.1f} kVA / {capacidad} kVA)"
                        ),
                        timestamp = ahora - timedelta(hours=random.randint(1, 6)),
                    ))

                if tipo == "robo_fuerte":
                    dif = round((1 - factor_decl) * 100, 1)
                    db.add(models.Alerta(
                        transformador_id = trans.id,
                        tipo   = "ROBO",
                        nivel  = "CRITICO",
                        descripcion = (
                            f"Diferencia declarada/real: {dif}%. "
                            "Patrón anómalo de madrugada detectado."
                        ),
                        timestamp = ahora - timedelta(hours=random.randint(1, 12)),
                    ))

                if tipo == "robo_moderado":
                    dif = round((1 - factor_decl) * 100, 1)
                    db.add(models.Alerta(
                        transformador_id = trans.id,
                        tipo   = "ROBO",
                        nivel  = "ADVERTENCIA",
                        descripcion = f"Diferencia declarada/real: {dif}%.",
                        timestamp = ahora - timedelta(hours=random.randint(1, 24)),
                    ))

                print(
                    f"   ✓ {trans.numero_serie} ({dist}) {capacidad} kVA "
                    f"| pico: {pico_pct*100:.0f}% | declarado: {factor_decl*100:.0f}% | {tipo}"
                )
                trans_n += 1

        db.commit()
        print(f"\n✅ {trans_n - 1} transformadores insertados con lecturas, abonados y alertas.")
        print("\nResumen de escenarios detectables:")
        print("  Robo fuerte      → diferencia ~42%, picos de madrugada → IsolationForest + regla negocio")
        print("  Robo moderado    → diferencia ~20%                     → regla de negocio")
        print("  Crítico estable  → siempre >90% carga                  → alertas de sobrecarga")
        print("  Crítico creciente→ tendencia 65%→95% en 30 días        → predicción polinomial")
        print("  Normal           → sin anomalías")

    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()


if __name__ == "__main__":
    main()
