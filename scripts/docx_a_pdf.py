"""
Convierte un .docx a PDF conservando encabezados, párrafos, viñetas, tablas y
enlaces clicables. Usa fpdf2 + la fuente Unicode DejaVuSans (acentos y símbolos).

Uso:
    python scripts/docx_a_pdf.py docs/Geoportal_Electrico_RD_Investigacion.docx
"""
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.text.hyperlink import Hyperlink
from docx.text.run import Run
from docx.oxml.ns import qn
from fpdf import FPDF
from fpdf.fonts import FontFace

FUENTE_DIR = "/usr/share/fonts/TTF"
AZUL = (20, 60, 110)
GRIS = (85, 85, 85)
ROJO = (176, 28, 46)
NEGRO = (0, 0, 0)
ENLACE = (5, 99, 193)


def iter_bloques(parent):
    for child in parent.element.body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, parent)
        elif child.tag == qn("w:tbl"):
            yield Table(child, parent)


def es_salto_pagina(p):
    return 'w:type="page"' in p._p.xml


def run_color(run):
    try:
        c = run.font.color.rgb
        if c is not None:
            return (c[0], c[1], c[2])
    except Exception:
        pass
    return None


def run_size(run):
    try:
        if run.font.size is not None:
            return run.font.size.pt
    except Exception:
        pass
    return None


class PDF(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("DejaVu", "I", 8)
        self.set_text_color(*GRIS)
        self.cell(0, 8, f"Geoportal Eléctrico RD — pág. {self.page_no()}", align="C")


def cargar_fuentes(pdf):
    pdf.add_font("DejaVu", "", f"{FUENTE_DIR}/DejaVuSans.ttf")
    pdf.add_font("DejaVu", "B", f"{FUENTE_DIR}/DejaVuSans-Bold.ttf")
    pdf.add_font("DejaVu", "I", f"{FUENTE_DIR}/DejaVuSans-Oblique.ttf")
    pdf.add_font("DejaVu", "BI", f"{FUENTE_DIR}/DejaVuSans-BoldOblique.ttf")


def render_encabezado(pdf, texto, nivel):
    pdf.ln(2)
    if nivel == 1:
        pdf.set_font("DejaVu", "B", 16); pdf.set_text_color(*AZUL)
    elif nivel == 2:
        pdf.set_font("DejaVu", "B", 13); pdf.set_text_color(*AZUL)
    else:
        pdf.set_font("DejaVu", "B", 11); pdf.set_text_color(*NEGRO)
    pdf.multi_cell(0, 7, texto)
    pdf.ln(1)


def render_centrado(pdf, p):
    for run in p.runs:
        txt = run.text
        if not txt.strip():
            continue
        size = run_size(run) or 13
        estilo = "B" if run.bold else ""
        col = run_color(run) or NEGRO
        pdf.set_font("DejaVu", estilo, size)
        pdf.set_text_color(*col)
        pdf.multi_cell(0, size * 0.5 + 2, txt, align="C")
    pdf.ln(2)


def render_parrafo_flujo(pdf, p, bullet=False):
    h = 5.2
    if bullet:
        pdf.set_x(pdf.l_margin + 4)
        pdf.set_font("DejaVu", "", 11); pdf.set_text_color(*NEGRO)
        pdf.write(h, "•  ")
    for item in p.iter_inner_content():
        if isinstance(item, Hyperlink):
            pdf.set_font("DejaVu", "", 10)
            pdf.set_text_color(*ENLACE)
            pdf.write(h, item.text, link=item.address)
            pdf.set_text_color(*NEGRO)
        elif isinstance(item, Run):
            txt = item.text
            if not txt:
                continue
            estilo = ""
            if item.bold:
                estilo += "B"
            if item.italic:
                estilo += "I"
            size = run_size(item) or 11
            col = run_color(item) or NEGRO
            pdf.set_font("DejaVu", estilo, size)
            pdf.set_text_color(*col)
            pdf.write(h, txt)
    pdf.ln(h + 1.5)
    pdf.set_x(pdf.l_margin)


def render_parrafo(pdf, p):
    estilo = (p.style.name or "").lower()
    if es_salto_pagina(p):
        pdf.add_page()
        return
    if estilo.startswith("heading 1") or estilo == "title":
        render_encabezado(pdf, p.text.strip(), 1); return
    if estilo.startswith("heading 2"):
        render_encabezado(pdf, p.text.strip(), 2); return
    if estilo.startswith("heading 3"):
        render_encabezado(pdf, p.text.strip(), 3); return
    if not p.text.strip():
        pdf.ln(2); return
    if p.alignment == WD_ALIGN_PARAGRAPH.CENTER:
        render_centrado(pdf, p); return
    bullet = "list bullet" in estilo
    render_parrafo_flujo(pdf, p, bullet=bullet)


def render_tabla(pdf, tabla):
    pdf.ln(1)
    filas = [[c.text.strip().replace("\n", " ") for c in fila.cells] for fila in tabla.rows]
    if not filas:
        return
    pdf.set_font("DejaVu", "", 9.5)
    pdf.set_text_color(*NEGRO)
    with pdf.table(
        first_row_as_headings=True,
        headings_style=FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=AZUL),
        cell_fill_color=(238, 242, 248),
        cell_fill_mode="ROWS",
        line_height=5.5,
    ) as table:
        for fila in filas:
            row = table.row()
            for celda in fila:
                row.cell(celda)
    pdf.ln(2)


def convertir(ruta_docx: str) -> str:
    doc = Document(ruta_docx)
    pdf = PDF(format="A4")
    pdf.set_auto_page_break(True, margin=18)
    pdf.set_margins(18, 16, 18)
    cargar_fuentes(pdf)
    pdf.add_page()
    pdf.set_font("DejaVu", "", 11)
    for bloque in iter_bloques(doc):
        if isinstance(bloque, Table):
            render_tabla(pdf, bloque)
        else:
            render_parrafo(pdf, bloque)
    salida = str(Path(ruta_docx).with_suffix(".pdf"))
    pdf.output(salida)
    return salida


if __name__ == "__main__":
    entrada = sys.argv[1] if len(sys.argv) > 1 else "docs/Geoportal_Electrico_RD_Investigacion.docx"
    out = convertir(entrada)
    print(f"PDF generado: {out}")
