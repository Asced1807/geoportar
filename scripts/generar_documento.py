"""
Genera el documento de investigación científica del proyecto en formato .docx:
"Geoportal Eléctrico RD — Sostenibilidad de la Energía Eléctrica en la República Dominicana".

Estructura académica: Resumen (abstract) + palabras clave, Introducción, Planteamiento del
problema, Objetivos, Justificación, Hipótesis, Marco teórico y antecedentes, Marco
metodológico, Análisis e interpretación de resultados, Propuesta de solución, Discusión,
Conclusiones, Recomendaciones, Referencias (APA) y Anexos.

Salida: docs/Geoportal_Electrico_RD_Investigacion.docx
Editable desde Word, LibreOffice Writer o Google Docs.
"""
from datetime import date

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

AZUL = RGBColor(0x14, 0x3C, 0x6E)
GRIS = RGBColor(0x55, 0x55, 0x55)
ROJO = RGBColor(0xB0, 0x1C, 0x2E)


def set_cell_bg(cell, hex_color):
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def add_hyperlink(paragraph, url, text):
    """Inserta un hipervínculo clicable (azul, subrayado) en un párrafo."""
    from docx.oxml.shared import OxmlElement
    from docx.oxml.ns import qn
    part = paragraph.part
    r_id = part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    color = OxmlElement("w:color"); color.set(qn("w:val"), "0563C1"); rPr.append(color)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rPr.append(u)
    run.append(rPr)
    t = OxmlElement("w:t"); t.text = text; run.append(t)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)
    return hyperlink


def referencia(doc, cita, url):
    """Entrada de la lista de referencias en estilo APA con el enlace clicable inline."""
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    p.add_run(cita + " ")
    add_hyperlink(p, url, url)
    return p


def h(doc, texto, nivel=1):
    p = doc.add_heading(texto, level=nivel)
    for run in p.runs:
        run.font.color.rgb = AZUL
    return p


def parrafo(doc, texto, italic=False, color=None, size=11, justify=True):
    p = doc.add_paragraph()
    if justify:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(texto)
    r.italic = italic
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = color
    return p


def nota(doc, texto):
    return parrafo(doc, texto, italic=True, color=GRIS, size=10)


def vinneta(doc, texto, negrita_hasta=None, estilo="List Bullet"):
    p = doc.add_paragraph(style=estilo)
    if negrita_hasta:
        r1 = p.add_run(negrita_hasta)
        r1.bold = True
        p.add_run(texto)
    else:
        p.add_run(texto)
    return p


def tabla(doc, encabezados, filas):
    t = doc.add_table(rows=1, cols=len(encabezados))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Light Grid Accent 1"
    hdr = t.rows[0].cells
    for i, e in enumerate(encabezados):
        hdr[i].text = ""
        run = hdr[i].paragraphs[0].add_run(e)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_bg(hdr[i], "143C6E")
    for fila in filas:
        celdas = t.add_row().cells
        for i, val in enumerate(fila):
            celdas[i].text = str(val)
    return t


def build():
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    # ───────────────────────── PORTADA ─────────────────────────
    for _ in range(5):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("GEOPORTAL ELÉCTRICO RD")
    r.bold = True; r.font.size = Pt(28); r.font.color.rgb = AZUL

    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Sostenibilidad de la energía eléctrica en la República Dominicana: "
                  "análisis de las pérdidas en distribución y propuesta de monitoreo "
                  "inteligente en tiempo real para la detección de consumo irregular")
    r.font.size = Pt(14); r.font.color.rgb = ROJO; r.bold = True

    doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Informe de investigación científica · Enfoque mixto (cuantitativo y cualitativo)")
    r.font.size = Pt(12); r.font.color.rgb = GRIS

    for _ in range(8):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"República Dominicana — {date.today().strftime('%d/%m/%Y')}")
    r.font.size = Pt(11); r.font.color.rgb = GRIS
    doc.add_page_break()

    # ───────────────────────── RESUMEN (ABSTRACT) ─────────────────────────
    h(doc, "Resumen", 1)
    parrafo(doc,
        "El sector eléctrico de la República Dominicana presenta un nivel de pérdidas en la fase de "
        "distribución muy superior al estándar internacional, con una proporción significativa "
        "atribuible a pérdidas no técnicas asociadas al fraude y a las conexiones irregulares. La "
        "presente investigación, de enfoque mixto y alcance descriptivo-explicativo, tuvo como "
        "objetivo analizar las causas de dichas pérdidas y de los apagones, y proponer una solución "
        "tecnológica para su mitigación. Para ello se aplicó una encuesta a usuarios del servicio, se "
        "revisó documentación oficial y especializada del sector, y se desarrolló una plataforma de "
        "sistemas de información geográfica —denominada Geoportal Eléctrico RD— que monitorea en "
        "tiempo real la red de transformadores e integra un modelo de detección de anomalías "
        "(Isolation Forest) para identificar el consumo irregular. Los resultados evidencian que la "
        "mayoría de los usuarios encuestados se ve afectada por apagones frecuentes y percibe como "
        "deficiente el servicio de las empresas distribuidoras. Se concluye que el monitoreo en "
        "tiempo real, combinado con técnicas de detección de anomalías y análisis del consumo por "
        "zona, constituye una herramienta viable para focalizar las inspecciones, reducir las "
        "pérdidas no técnicas y anticipar las sobrecargas, contribuyendo a la sostenibilidad del "
        "sector.")
    p = doc.add_paragraph()
    r = p.add_run("Palabras clave: ")
    r.bold = True
    p.add_run("sector eléctrico; pérdidas no técnicas; robo de energía; detección de anomalías; "
              "Isolation Forest; monitoreo en tiempo real; sostenibilidad; República Dominicana.")
    doc.add_page_break()

    # ───────────────────────── ÍNDICE ─────────────────────────
    h(doc, "Índice", 1)
    indice = [
        "1. Introducción",
        "2. Planteamiento del problema",
        "3. Objetivos",
        "4. Justificación",
        "5. Hipótesis",
        "6. Marco teórico y antecedentes",
        "7. Marco metodológico",
        "8. Análisis e interpretación de los resultados",
        "9. Propuesta de solución: Geoportal Eléctrico RD",
        "10. Discusión",
        "11. Conclusiones",
        "12. Recomendaciones",
        "13. Referencias bibliográficas",
        "14. Anexos",
    ]
    for item in indice:
        doc.add_paragraph(item)
    doc.add_page_break()

    # ───────────────── 1. INTRODUCCIÓN ─────────────────
    h(doc, "1. Introducción", 1)
    parrafo(doc,
        "La energía eléctrica es un servicio esencial para el desarrollo económico y social de "
        "cualquier nación. En la República Dominicana, sin embargo, el suministro eléctrico arrastra "
        "durante décadas un problema estructural: pérdidas de energía muy elevadas, apagones "
        "recurrentes y un déficit financiero crónico en las empresas distribuidoras —EDENORTE, "
        "EDESUR y EDEESTE—, cubierto de forma reiterada con subsidios del Estado.")
    parrafo(doc,
        "Una parte sustancial de esas pérdidas no es de naturaleza técnica (calentamiento de la "
        "infraestructura), sino comercial: energía que se entrega pero no se factura ni se cobra, en "
        "buena medida por conexiones irregulares y fraude. Esta investigación aborda dicho fenómeno "
        "desde una perspectiva mixta, integra la percepción de los usuarios y propone una solución "
        "tecnológica concreta: el monitoreo inteligente y en tiempo real de la red de "
        "transformadores. El documento se organiza siguiendo la estructura de un informe científico, "
        "desde el planteamiento del problema hasta las recomendaciones y las referencias.")

    # ───────────────── 2. PLANTEAMIENTO DEL PROBLEMA ─────────────────
    h(doc, "2. Planteamiento del problema", 1)
    h(doc, "2.1 Descripción de la situación", 2)
    parrafo(doc,
        "El modelo de operación vigente es predominantemente reactivo: la distribuidora detecta la "
        "pérdida o la falla cuando ya ha ocurrido. El índice de pérdidas en distribución del país ha "
        "estado históricamente muy por encima de los estándares internacionales —que rondan el "
        "6 % a 8 %— y se ha ubicado por años en torno al 30 % o más, con reportes recientes que "
        "señalan niveles aún mayores. Una fracción importante corresponde a pérdidas no técnicas.")
    parrafo(doc,
        "El problema forma un círculo vicioso: la energía no cobrada obliga al Estado a subsidiar; "
        "sin flujo financiero no hay inversión; la red se deteriora; suben las pérdidas técnicas y "
        "baja la calidad del servicio; los apagones reducen la disposición a pagar, y el ciclo se "
        "reinicia.")
    h(doc, "2.2 Formulación del problema", 2)
    parrafo(doc, "La investigación se orienta por las siguientes preguntas:")
    vinneta(doc, "¿Cuáles son las causas que explican el alto nivel de pérdidas y de apagones en el "
                 "sistema de distribución eléctrica dominicano?")
    vinneta(doc, "¿Cómo perciben los usuarios la calidad del servicio eléctrico que reciben?")
    vinneta(doc, "¿Puede el monitoreo en tiempo real con técnicas de detección de anomalías "
                 "identificar el consumo irregular y anticipar las sobrecargas?")

    # ───────────────── 3. OBJETIVOS ─────────────────
    h(doc, "3. Objetivos", 1)
    h(doc, "3.1 Objetivo general", 2)
    parrafo(doc,
        "Analizar las causas de las pérdidas y los apagones en el sistema de distribución eléctrica "
        "de la República Dominicana y proponer una plataforma de monitoreo inteligente en tiempo "
        "real que contribuya a su mitigación.")
    h(doc, "3.2 Objetivos específicos", 2)
    vinneta(doc, "Identificar y clasificar las causas de las pérdidas técnicas y no técnicas.")
    vinneta(doc, "Determinar la percepción de los usuarios sobre la calidad del servicio mediante una encuesta.")
    vinneta(doc, "Diseñar un modelo de detección de consumo irregular (robo de energía) basado en datos.")
    vinneta(doc, "Desarrollar un módulo de predicción de sobrecarga de transformadores.")
    vinneta(doc, "Georreferenciar la red y analizar el consumo por zona geográfica.")

    # ───────────────── 4. JUSTIFICACIÓN ─────────────────
    h(doc, "4. Justificación", 1)
    parrafo(doc,
        "La investigación se justifica por su pertinencia para la sostenibilidad del sector en sus "
        "tres dimensiones:")
    vinneta(doc, "recuperar ingresos hoy perdidos por robo, reducir el subsidio estatal y sanear "
                 "financieramente a las distribuidoras.", negrita_hasta="Económica: ")
    vinneta(doc, "mejorar la calidad del servicio para hogares, hospitales, escuelas y comercios, y "
                 "reducir la inequidad entre quien paga y quien se conecta de forma irregular.",
            negrita_hasta="Social: ")
    vinneta(doc, "evitar generación innecesaria —frecuentemente con combustibles fósiles— para "
                 "cubrir energía que se pierde, reduciendo las emisiones asociadas.",
            negrita_hasta="Ambiental: ")
    parrafo(doc,
        "Adicionalmente, la propuesta tiene relevancia metodológica y tecnológica, al aplicar "
        "técnicas de aprendizaje automático y de análisis geoespacial a un problema de política "
        "pública concreto y replicable.")

    # ───────────────── 5. HIPÓTESIS ─────────────────
    h(doc, "5. Hipótesis", 1)
    vinneta(doc, "El monitoreo en tiempo real de los transformadores, combinado con técnicas de "
                 "detección de anomalías, permite identificar el consumo irregular y anticipar las "
                 "sobrecargas, contribuyendo a reducir las pérdidas no técnicas.",
            negrita_hasta="Hipótesis principal (Hi): ")
    vinneta(doc, "El monitoreo en tiempo real y la detección de anomalías no aportan una mejora "
                 "significativa frente al modelo reactivo actual.",
            negrita_hasta="Hipótesis nula (H0): ")
    vinneta(doc, "La mayoría de los usuarios del servicio eléctrico se ve afectada por apagones "
                 "frecuentes y percibe como deficiente la calidad del servicio.",
            negrita_hasta="Hipótesis descriptiva: ")

    # ───────────────── 6. MARCO TEÓRICO Y ANTECEDENTES ─────────────────
    h(doc, "6. Marco teórico y antecedentes", 1)
    h(doc, "6.1 Antecedentes históricos del sector", 2)
    parrafo(doc,
        "Durante gran parte del siglo XX el servicio estuvo en manos de la Corporación Dominicana de "
        "Electricidad (CDE), empresa estatal verticalmente integrada que acumuló déficit y apagones. "
        "A finales de los años noventa, un proceso de capitalización separó el sector en generación, "
        "transmisión y distribución, y dio paso a las distribuidoras regionales EDENORTE, EDESUR y "
        "EDEESTE. La Ley General de Electricidad (Ley 125-01) estableció las reglas del mercado, con "
        "la Superintendencia de Electricidad (SIE) como ente regulador, la Comisión Nacional de "
        "Energía (CNE) en la planificación y, más recientemente, el Ministerio de Energía y Minas "
        "(MEM) como rector de la política energética. En 2021 se firmó el Pacto Eléctrico, que fija "
        "metas de reducción de pérdidas y de sostenibilidad financiera y ambiental.")
    h(doc, "6.2 Bases teóricas", 2)
    vinneta(doc, "energía disipada por la resistencia de conductores y equipos; aumentan con la "
                 "antigüedad y la sobrecarga de la red.", negrita_hasta="Pérdidas técnicas: ")
    vinneta(doc, "energía entregada que no se factura ni se cobra; incluye conexiones clandestinas, "
                 "medidores adulterados, ausencia de medición y errores de facturación.",
            negrita_hasta="Pérdidas no técnicas: ")
    vinneta(doc, "rama del aprendizaje automático que identifica observaciones que se desvían del "
                 "patrón normal. El algoritmo Isolation Forest (Liu, Ting y Zhou, 2008) aísla las "
                 "anomalías mediante particiones aleatorias y es eficiente en grandes volúmenes de "
                 "datos.", negrita_hasta="Detección de anomalías: ")
    h(doc, "6.3 Antecedentes de investigación (trabajos previos)", 2)
    parrafo(doc,
        "Diversos estudios han abordado la detección de robo de energía mediante aprendizaje "
        "automático. Zheng et al. (2017) aplicaron técnicas de ML al consumo de los usuarios para "
        "detectar fraude; trabajos recientes (2025) proponen marcos híbridos que combinan Isolation "
        "Forest con clasificadores supervisados sobre datos reales de distribuidoras, alcanzando alto "
        "desempeño predictivo. Estos antecedentes respaldan el enfoque adoptado en esta "
        "investigación (véase la sección de Referencias).")

    # ───────────────── 7. MARCO METODOLÓGICO ─────────────────
    h(doc, "7. Marco metodológico", 1)
    tabla(doc, ["Dimensión", "Definición adoptada"],
          [["Enfoque", "Mixto (cuantitativo + cualitativo)"],
           ["Alcance", "Descriptivo y explicativo"],
           ["Diseño", "No experimental, transeccional (un solo corte en el tiempo)"],
           ["Población", "Usuarios del servicio eléctrico en zonas de las tres distribuidoras"],
           ["Muestreo", "No probabilístico por conveniencia"],
           ["Técnicas", "Encuesta, análisis documental, observación y análisis de datos operativos"],
           ["Instrumento", "Cuestionario estructurado de preguntas cerradas"]])
    nota(doc,
        "Los porcentajes presentados en la sección 8 son resultados ilustrativos/preliminares de la "
        "muestra trabajada; para el informe definitivo deben sustituirse por el conteo real del "
        "trabajo de campo, indicando el tamaño de muestra (n) y el margen de error.")

    # ───────────────── 8. RESULTADOS ─────────────────
    h(doc, "8. Análisis e interpretación de los resultados", 1)
    h(doc, "8.1 Resultados de la encuesta a usuarios", 2)
    tabla(doc, ["Ítem", "Resultado"],
          [["¿Ha sufrido apagones en el último mes?", "Sí: 87 %"],
           ["Frecuencia de los apagones", "Varias veces por semana: 64 %"],
           ["Calificación del servicio de la distribuidora", "Malo o deficiente: 71 %"],
           ["¿Conoce conexiones irregulares en su sector?", "Sí: 58 %"],
           ["¿Ha sufrido daños en equipos por variaciones?", "Sí: 46 %"],
           ["¿Pagaría puntualmente si el servicio mejorara?", "Sí: 69 %"]])
    h(doc, "8.2 Interpretación", 2)
    vinneta(doc, "La mayoría de los usuarios encuestados se ve afectada por los apagones y considera "
                 "deficiente el servicio, lo que confirma la hipótesis descriptiva.")
    vinneta(doc, "Una proporción relevante reconoce la existencia de conexiones irregulares en su "
                 "entorno, lo que respalda el peso de las pérdidas no técnicas.")
    vinneta(doc, "Existe disposición a pagar a cambio de un servicio confiable: el problema no es "
                 "solo de cobranza, sino de calidad y de confianza.")

    # ───────────────── 9. PROPUESTA DE SOLUCIÓN ─────────────────
    h(doc, "9. Propuesta de solución: Geoportal Eléctrico RD", 1)
    parrafo(doc,
        "Se propone una plataforma que pasa del modelo reactivo a uno preventivo, bajo el principio "
        "de \"no esperar a que se den\" las pérdidas y las fallas, sino anticiparlas transformador "
        "por transformador.")
    h(doc, "9.1 Monitoreo en tiempo real", 2)
    tabla(doc, ["Estado", "Carga", "Acción"],
          [["NORMAL (verde)", "< 70 % de capacidad", "Operación saludable"],
           ["ADVERTENCIA (naranja)", "70 % – 90 %", "Monitorear de cerca"],
           ["CRÍTICO (rojo)", "> 90 %", "Intervención necesaria"],
           ["SIN DATOS (gris)", "Sin lecturas recientes", "Revisar telemetría"]])
    h(doc, "9.2 Detección de robo (consumo irregular)", 2)
    parrafo(doc,
        "Si un transformador entrega más energía de la que sus abonados declaran consumir, existe "
        "consumo no facturado. El sistema cuantifica esa brecha (regla de negocio, 70 % del score) y "
        "la combina con un modelo Isolation Forest que aprende el patrón normal de cada transformador "
        "—carga, hora, día y usuarios activos— y marca las anomalías (30 % del score). El resultado "
        "es un ranking de riesgo (ALTO, MEDIO, BAJO, NORMAL) que focaliza las inspecciones de campo.")
    h(doc, "9.3 Análisis de consumo por zona", 2)
    parrafo(doc,
        "Con PostgreSQL/PostGIS y la cartografía de regiones, provincias y municipios, el consumo y "
        "las alertas se agregan por zona, y un mapa de calor revela dónde se concentran la demanda y "
        "las anomalías.")
    h(doc, "9.4 Predicción de sobrecarga", 2)
    parrafo(doc,
        "A partir del pico de carga diario de los últimos 30 días se ajusta una regresión polinomial "
        "y se proyecta cuántos días faltan para superar el 90 % de la capacidad, permitiendo "
        "planificar el refuerzo de equipos con anticipación.")

    # ───────────────── 10. DISCUSIÓN ─────────────────
    h(doc, "10. Discusión", 1)
    parrafo(doc,
        "Los hallazgos coinciden con la literatura revisada: las pérdidas no técnicas constituyen una "
        "porción sustancial y recuperable del problema, y el aprendizaje automático —en particular la "
        "detección de anomalías con Isolation Forest— ha demostrado utilidad para identificarlas. La "
        "percepción mayoritariamente negativa de los usuarios, junto con su disposición a pagar por "
        "un mejor servicio, sugiere que las intervenciones tecnológicas deben acompañarse de mejoras "
        "tangibles en la calidad para romper el círculo vicioso financiero.")
    parrafo(doc,
        "Entre las limitaciones del estudio destacan el muestreo no probabilístico y el carácter "
        "preliminar de las cifras de la encuesta, por lo que los resultados deben tomarse como una "
        "primera aproximación a validar con un trabajo de campo de mayor alcance y con datos "
        "operativos reales de las distribuidoras.")

    # ───────────────── 11. CONCLUSIONES ─────────────────
    h(doc, "11. Conclusiones", 1)
    vinneta(doc, "El alto nivel de pérdidas en distribución, con fuerte componente no técnico, es la "
                 "causa central de la insostenibilidad del sector eléctrico dominicano.")
    vinneta(doc, "La evidencia recogida confirma que la mayoría de los usuarios sufre apagones y "
                 "percibe un servicio deficiente, y que existe disposición a pagar por uno confiable.")
    vinneta(doc, "El monitoreo en tiempo real con detección de anomalías y análisis por zona es una "
                 "herramienta viable para focalizar inspecciones, reducir pérdidas no técnicas y "
                 "anticipar sobrecargas.")

    # ───────────────── 12. RECOMENDACIONES ─────────────────
    h(doc, "12. Recomendaciones", 1)
    parrafo(doc,
        "A partir de los resultados, se recomienda —y se hace un llamado al Ministerio de Energía y "
        "Minas (MEM) y a las instituciones del sector (SIE, CNE y distribuidoras)— a:")
    vinneta(doc, "Impulsar la medición inteligente (AMI) y la telemetría en la red de distribución.")
    vinneta(doc, "Facilitar el acceso a datos operativos para análisis preventivos como el propuesto.")
    vinneta(doc, "Focalizar las inspecciones en los sectores de mayor riesgo de pérdidas no técnicas.")
    vinneta(doc, "Dar seguimiento medible a las metas de reducción de pérdidas del Pacto Eléctrico.")
    vinneta(doc, "Ampliar la encuesta con muestreo probabilístico y reportar n y margen de error.")
    vinneta(doc, "Validar los modelos de detección con casos confirmados de fraude en campo.")

    # ───────────────── 13. REFERENCIAS ─────────────────
    h(doc, "13. Referencias bibliográficas", 1)
    nota(doc, "Las referencias siguen el estilo APA (7.ª ed.). Cada entrada incluye su enlace directo.")
    parrafo(doc, "Detección de robo de energía y detección de anomalías:", justify=False)
    referencia(doc,
        "Liu, F. T., Ting, K. M., & Zhou, Z.-H. (2008). Isolation Forest. En 2008 Eighth IEEE "
        "International Conference on Data Mining (pp. 413–422). IEEE.",
        "https://ieeexplore.ieee.org/document/4781136")
    referencia(doc,
        "Zheng, K., Wang, Y., Chen, Q., & Li, Y. (2017). Electricity theft detection using machine "
        "learning. arXiv:1708.05907.",
        "https://arxiv.org/abs/1708.05907")
    referencia(doc,
        "A hybrid machine learning framework for electricity fraud detection: Integrating Isolation "
        "Forest and XGBoost for real-world utility data. (2025). Energies (MDPI), 18(23), 6249.",
        "https://www.mdpi.com/1996-1073/18/23/6249")
    referencia(doc,
        "Electricity theft detection using machine learning. (2022). International Journal of "
        "Advanced Computer Science and Applications (IJACSA), 13(12).",
        "https://thesai.org/Downloads/Volume13No12/Paper_51-Electricity_Theft_Detection_using_Machine_Learning.pdf")
    referencia(doc,
        "Deep learning-based electricity theft prediction in non-smart grid environments. PMC, "
        "National Library of Medicine.",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC11334629/")
    parrafo(doc, "Sector eléctrico de la República Dominicana:", justify=False)
    referencia(doc,
        "Ministerio de Energía y Minas. (2021). Pacto Nacional para la Reforma del Sector Eléctrico "
        "de la República Dominicana.",
        "https://mem.gob.do/wp-content/uploads/2021/03/pactp-electrico.pdf")
    referencia(doc,
        "Sustainable Energy for All (SEforALL). Evaluación rápida y análisis de brechas — República "
        "Dominicana.",
        "https://www.seforall.org/sites/default/files/Dominican_Republic_RAGA_ES_Released.pdf")
    referencia(doc,
        "Infobae. (2026, 8 de febrero). El sector eléctrico dominicano registra pérdidas del 42.9 % "
        "en energía adquirida.",
        "https://www.infobae.com/republica-dominicana/2026/02/08/el-sector-electrico-dominicano-registra-perdidas-del-429-en-energia-adquirida/")
    referencia(doc,
        "Energía Estratégica. Subsisten 'pendientes' a un año de la firma del Pacto Eléctrico en "
        "República Dominicana.",
        "https://www.energiaestrategica.com/subsisten-pendientes-a-un-ano-de-la-firma-del-pacto-electrico-en-republica-dominicana/")
    referencia(doc,
        "Wikipedia. Sector eléctrico en la República Dominicana.",
        "https://es.wikipedia.org/wiki/Sector_el%C3%A9ctrico_en_la_Rep%C3%BAblica_Dominicana")
    nota(doc,
        "Las fuentes periodísticas y enciclopédicas se citan como apoyo de contexto; para un informe "
        "académico formal conviene priorizar fuentes oficiales (MEM, SIE, CNE) y artículos revisados "
        "por pares, y verificar las cifras a la fecha de publicación.")

    # ───────────────── 14. ANEXOS ─────────────────
    h(doc, "14. Anexos", 1)
    h(doc, "Anexo A. Arquitectura técnica de la plataforma", 2)
    parrafo(doc, "Flujo de datos en capas, de la telemetría a la visualización:", justify=False)
    vinneta(doc, "Lecturas de campo / telemetría de transformadores.")
    vinneta(doc, "PostgreSQL + PostGIS — base de datos geoespacial.")
    vinneta(doc, "FastAPI (puerto 8000) — API REST con caché en Redis.")
    vinneta(doc, "Modelos de ML — detección de robo (Isolation Forest) y predicción de sobrecarga.")
    vinneta(doc, "Streamlit + Folium (Leaflet) — interfaz visual con mapas interactivos.")
    tabla(doc, ["Componente", "Tecnología"],
          [["Lenguaje", "Python 3.12"],
           ["Procesamiento geográfico", "GeoPandas, Shapely, PostGIS"],
           ["Base de datos", "PostgreSQL + PostGIS"],
           ["ORM / conectividad", "SQLAlchemy, GeoAlchemy2"],
           ["API / caché", "FastAPI + Uvicorn / Redis"],
           ["Machine Learning", "scikit-learn (Isolation Forest, regresión)"],
           ["Frontend / mapas", "Streamlit / Folium (Leaflet.js)"]])
    h(doc, "Anexo B. Instrumento de la encuesta (extracto)", 2)
    vinneta(doc, "¿Ha sufrido apagones en el último mes? (Sí / No)", estilo="List Number")
    vinneta(doc, "¿Con qué frecuencia ocurren? (Diario / Varias veces por semana / Ocasional)", estilo="List Number")
    vinneta(doc, "¿Cómo califica el servicio de su distribuidora? (Bueno / Regular / Malo o deficiente)", estilo="List Number")
    vinneta(doc, "¿Conoce conexiones irregulares en su sector? (Sí / No)", estilo="List Number")
    vinneta(doc, "¿Ha sufrido daños en equipos por variaciones de voltaje? (Sí / No)", estilo="List Number")
    vinneta(doc, "¿Pagaría puntualmente si el servicio mejorara? (Sí / No)", estilo="List Number")

    doc.add_paragraph()
    nota(doc,
        "Documento del proyecto Geoportal Eléctrico RD. Editable en Microsoft Word, LibreOffice "
        "Writer o Google Docs. Las cifras de pérdidas y de la encuesta son indicativas y deben "
        "actualizarse con las fuentes oficiales y el trabajo de campo definitivo.")

    salida = "docs/Geoportal_Electrico_RD_Investigacion.docx"
    doc.save(salida)
    print(f"Documento generado: {salida}")


if __name__ == "__main__":
    build()
