"""Tarifa residencial BTS-1 y verificador de facturas.

Objetivo: que cualquier persona pueda comprobar si su factura cuadra con la tarifa oficial y con
los aparatos que tiene, y entender POR QUÉ un mismo consumo puede salir mucho más caro:

  1. Salto del bloque 701: desde 701 kWh TODO el consumo se cobra al precio del último bloque
     (no solo el excedente). 1 kWh de más puede costar casi RD$2 000.
  2. Periodos de facturación de distinta duración: con el mismo consumo diario, un ciclo de
     35 días puede cruzar el umbral de 700 kWh y uno de 30 no.
  3. Lecturas estimadas seguidas de una lectura real: el consumo acumulado se cobra en un solo
     mes y cae en el bloque más caro.

Tarifa: SIE-079-2026-TF (tarifas de transición BTS-1, jul-sep 2026), según El Caribe (15-sep-2026).
Hay que actualizar TARIFAS cuando la SIE publique la resolución de cada trimestre.
"""

from dataclasses import dataclass

FUENTE_TARIFA = "SIE-079-2026-TF (BTS-1, julio-septiembre 2026)"

# RD$/kWh por bloque: (hasta_kwh, precio). Último bloque: desde 701 kWh, TODO el consumo a ese precio.
TARIFAS: dict[str, dict] = {
    "EDESUR":   {"bloques": [(200, 6.05), (300, 8.59), (700, 12.89)], "plano_701": 13.09, "cargo_fijo": 128.59},
    "EDENORTE": {"bloques": [(200, 5.97), (300, 8.51), (700, 13.83)], "plano_701": 14.04, "cargo_fijo": 126.81},
    "EDEESTE":  {"bloques": [(200, 6.17), (300, 8.71), (700, 13.04)], "plano_701": 13.26, "cargo_fijo": 127.83},
}

# Catálogo de aparatos: potencia típica (kW) y factor de ciclo (fracción del tiempo encendido el
# compresor/resistencia). Son valores de referencia: la placa de cada aparato manda.
APARATOS: dict[str, dict] = {
    "Aire acondicionado 12 000 BTU (convencional)": {"kw": 1.20, "ciclo": 0.70, "horas": 8},
    "Aire acondicionado 12 000 BTU (inverter)":     {"kw": 0.95, "ciclo": 0.55, "horas": 8},
    "Aire acondicionado 18 000 BTU":                {"kw": 1.80, "ciclo": 0.70, "horas": 8},
    "Aire acondicionado 24 000 BTU":                {"kw": 2.40, "ciclo": 0.70, "horas": 8},
    "Nevera / refrigerador":                        {"kw": 0.15, "ciclo": 0.40, "horas": 24},
    "Freezer / congelador":                         {"kw": 0.20, "ciclo": 0.45, "horas": 24},
    "Nevera comercial (colmado)":                   {"kw": 0.45, "ciclo": 0.55, "horas": 24},
    "Televisor":                                    {"kw": 0.10, "ciclo": 1.00, "horas": 5},
    "Abanico":                                      {"kw": 0.06, "ciclo": 1.00, "horas": 8},
    "Bombillo LED":                                 {"kw": 0.01, "ciclo": 1.00, "horas": 6},
    "Computadora / laptop":                         {"kw": 0.10, "ciclo": 1.00, "horas": 6},
    "Router / módem":                               {"kw": 0.01, "ciclo": 1.00, "horas": 24},
    "Lavadora":                                     {"kw": 0.50, "ciclo": 1.00, "horas": 1},
    "Secadora eléctrica":                           {"kw": 3.00, "ciclo": 1.00, "horas": 1},
    "Plancha":                                      {"kw": 1.20, "ciclo": 0.60, "horas": 0.5},
    "Microondas":                                   {"kw": 1.10, "ciclo": 1.00, "horas": 0.3},
    "Calentador de agua eléctrico":                 {"kw": 3.00, "ciclo": 0.30, "horas": 3},
    "Bomba de agua":                                {"kw": 0.75, "ciclo": 1.00, "horas": 1},
    "Olla arrocera / estufa eléctrica":             {"kw": 0.80, "ciclo": 0.70, "horas": 1},
}


def costo(kwh: float, ede: str) -> float:
    """Monto en RD$ de un consumo según la BTS-1 (energía + cargo fijo)."""
    t = TARIFAS[ede]
    if kwh > 700:
        energia = kwh * t["plano_701"]
    else:
        energia, desde = 0.0, 0.0
        for hasta, precio in t["bloques"]:
            tramo = max(0.0, min(kwh, hasta) - desde)
            energia += tramo * precio
            desde = hasta
    return round(energia + t["cargo_fijo"], 2)


def consumo_aparatos(lista: list[dict], dias: int = 30) -> dict:
    """lista = [{"aparato": nombre, "cantidad": n, "horas": h (opcional)}] → kWh del periodo."""
    detalle, total = [], 0.0
    for a in lista:
        ref = APARATOS.get(a["aparato"])
        if not ref or a.get("cantidad", 0) <= 0:
            continue
        horas = a.get("horas", ref["horas"])
        kwh = ref["kw"] * ref["ciclo"] * horas * a["cantidad"] * dias
        detalle.append({"aparato": a["aparato"], "cantidad": a["cantidad"], "horas_dia": horas,
                        "kwh_periodo": round(kwh, 1)})
        total += kwh
    detalle.sort(key=lambda d: -d["kwh_periodo"])
    return {"kwh": round(total, 1), "dias": dias, "detalle": detalle}


@dataclass
class Hallazgo:
    nivel: str      # ALTO | MEDIO | INFO
    titulo: str
    detalle: str


def verificar(ede: str, dias: int, kwh: float, monto: float, lectura: str = "no_se",
              kwh_anterior: float | None = None, monto_anterior: float | None = None,
              aparatos: list[dict] | None = None) -> dict:
    """Compara una factura con la tarifa oficial, con el consumo esperado y con el mes anterior."""
    h: list[Hallazgo] = []
    esperado = costo(kwh, ede)
    t = TARIFAS[ede]

    # 1. ¿El monto cuadra con la tarifa para esos kWh?
    dif = monto - esperado
    if abs(dif) > max(50, 0.05 * esperado):
        h.append(Hallazgo("ALTO" if dif > 0 else "MEDIO", "El monto no cuadra con la tarifa oficial",
                          f"Para {kwh:.0f} kWh la tarifa {FUENTE_TARIFA} da RD${esperado:,.2f} y la factura dice "
                          f"RD${monto:,.2f} (diferencia RD${dif:+,.2f}). Si no hay atrasos, reconexión u otros "
                          f"cargos que lo expliquen, hay que reclamar."))

    # 2. Duración del periodo y salto del bloque 701
    kwh_30 = kwh / dias * 30
    if dias != 30:
        c30 = costo(kwh_30, ede) * dias / 30
        if monto > c30 * 1.05 and kwh > 700 >= kwh_30:
            h.append(Hallazgo("ALTO", "El periodo largo te empujó al bloque más caro",
                              f"El periodo tiene {dias} días. Con el mismo consumo diario, en 30 días serían "
                              f"{kwh_30:.0f} kWh (debajo de 701) y pagarías unos RD${c30:,.0f} prorrateados, "
                              f"no RD${monto:,.0f}. La diferencia (≈RD${monto - c30:,.0f}) la causa solo la "
                              f"duración del ciclo."))
        elif dias > 33:
            h.append(Hallazgo("MEDIO", "Periodo de facturación más largo de lo normal",
                              f"{dias} días facturados. Un ciclo largo suma más kWh y puede subir de bloque."))
    if 700 < kwh <= 800:
        salto = costo(kwh, ede) - costo(700, ede)
        h.append(Hallazgo("MEDIO", "Estás justo encima del umbral de 700 kWh",
                          f"Desde 701 kWh se cobra TODO el consumo a RD${t['plano_701']}/kWh. Con 700 kWh "
                          f"pagarías RD${costo(700, ede):,.0f}; con {kwh:.0f} kWh pagas RD${costo(kwh, ede):,.0f} "
                          f"(+RD${salto:,.0f} por {kwh - 700:.0f} kWh de más)."))

    # 3. Lectura estimada y cobro acumulado
    if lectura == "estimada":
        h.append(Hallazgo("MEDIO", "Lectura estimada",
                          "La EDE no leyó el medidor y facturó un promedio. Cuando vuelva a leer, cobrará en un "
                          "solo mes todo lo que faltó y puede caer en el bloque de 701 kWh. Pide la lectura real."))
    if lectura == "real_tras_estimada" and kwh_anterior:
        meses = 2
        repartido = costo(kwh / meses, ede) * meses
        if costo(kwh, ede) > repartido * 1.05:
            h.append(Hallazgo("ALTO", "Cobro acumulado tras lecturas estimadas",
                              f"Si estos {kwh:.0f} kWh corresponden a {meses} meses, repartidos costarían "
                              f"RD${repartido:,.0f}; cobrados juntos cuestan RD${costo(kwh, ede):,.0f}. "
                              f"Tienes derecho a pedir que se reparta por meses."))

    # 4. Comparación con el mes anterior
    if kwh_anterior and monto_anterior:
        r_kwh, r_monto = kwh / max(kwh_anterior, 1), monto / max(monto_anterior, 1)
        if r_monto >= 2 and r_kwh < 1.3:
            h.append(Hallazgo("ALTO", "El monto se disparó sin que subiera el consumo",
                              f"El consumo cambió ×{r_kwh:.2f} pero el monto ×{r_monto:.2f}. Eso no lo explica la "
                              f"tarifa: revisa cargos adicionales, cambio de tarifa o error de lectura."))
        elif r_kwh >= 2:
            h.append(Hallazgo("MEDIO", "El consumo facturado se duplicó o más",
                              f"De {kwh_anterior:.0f} a {kwh:.0f} kWh. Si no compraste aparatos ni cambiaste "
                              f"hábitos, puede ser lectura errónea, medidor dañado o una conexión ajena."))

    # 5. Comparación con los aparatos declarados
    estimado = None
    if aparatos:
        estimado = consumo_aparatos(aparatos, dias)
        e = estimado["kwh"]
        if e > 0 and kwh > 1.5 * e:
            h.append(Hallazgo("ALTO", "Te facturan mucho más de lo que consumen tus aparatos",
                              f"Con los aparatos que indicaste, lo esperable son unos {e:.0f} kWh "
                              f"(≈RD${costo(e, ede):,.0f}) y te facturan {kwh:.0f} kWh. Pide revisión del "
                              f"medidor y de la acometida (puede haber una conexión ajena a tu medidor)."))
        elif e > 0 and kwh < 0.5 * e:
            h.append(Hallazgo("MEDIO", "Te facturan menos de lo esperable",
                              f"Lo esperable son unos {e:.0f} kWh. Puede ser una lectura estimada baja que luego "
                              f"llegará acumulada."))

    if not h:
        h.append(Hallazgo("INFO", "La factura cuadra",
                          "El monto corresponde a la tarifa oficial y no se ven saltos anómalos."))

    reclamar = any(x.nivel == "ALTO" for x in h)
    carta = None
    if reclamar:
        puntos = "\n".join(f"- {x.titulo}: {x.detalle}" for x in h if x.nivel == "ALTO")
        for a, b in [("te facturan", "me facturan"), ("Te facturan", "Me facturan"), ("te empujó", "me empujó"),
                     ("tus aparatos", "mis aparatos"), ("que indicaste", "que tengo"), ("pagarías", "pagaría"),
                     ("Pide revisión", "Solicito revisión"), ("revisa cargos", "solicito revisar cargos"),
                     ("Tienes derecho a pedir", "Solicito"), ("compraste", "compré"), ("cambiaste", "cambié")]:
            puntos = puntos.replace(a, b)
        carta = (f"Señores de {ede} / Protecom:\n\nSolicito la revisión de mi factura de {dias} días, con "
                 f"{kwh:.0f} kWh y un monto de RD${monto:,.2f}, por lo siguiente:\n{puntos}\n\n"
                 f"Pido la lectura real del medidor, la revisión de la acometida y la reliquidación según la "
                 f"tarifa vigente ({FUENTE_TARIFA}).\n\nAtentamente,")
    return {
        "monto_tarifa": esperado, "kwh_equivalente_30_dias": round(kwh_30, 1),
        "costo_700": costo(700, ede), "costo_701": costo(701, ede),
        "consumo_aparatos": estimado, "reclamar": reclamar, "carta_reclamo": carta,
        "hallazgos": [x.__dict__ for x in h], "fuente_tarifa": FUENTE_TARIFA,
    }
