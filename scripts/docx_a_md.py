"""
Convierte un .docx a Markdown legible (para leer/editar en nvim u otro editor).

Uso:
    python scripts/docx_a_md.py docs/Geoportal_Electrico_RD_Investigacion.docx

Genera el .md junto al .docx con el mismo nombre base.
"""
import sys
from pathlib import Path

from docx import Document
from docx.document import Document as _Doc
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.oxml.ns import qn


def iter_bloques(parent):
    """Itera párrafos y tablas en el orden real del documento."""
    body = parent.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, parent)
        elif child.tag == qn("w:tbl"):
            yield Table(child, parent)


def tabla_md(tabla):
    filas = []
    for fila in tabla.rows:
        filas.append([c.text.strip().replace("\n", " ") for c in fila.cells])
    if not filas:
        return ""
    cols = len(filas[0])
    out = ["| " + " | ".join(filas[0]) + " |",
           "| " + " | ".join(["---"] * cols) + " |"]
    for f in filas[1:]:
        out.append("| " + " | ".join(f) + " |")
    return "\n".join(out)


def parrafo_md(p):
    txt = p.text.strip()
    if not txt:
        return ""
    estilo = (p.style.name or "").lower()
    if estilo.startswith("heading 1") or estilo == "title":
        return f"# {txt}"
    if estilo.startswith("heading 2"):
        return f"## {txt}"
    if estilo.startswith("heading 3"):
        return f"### {txt}"
    if "list bullet" in estilo:
        return f"- {txt}"
    if "list number" in estilo:
        return f"1. {txt}"
    return txt


def convertir(ruta_docx: str) -> str:
    doc = Document(ruta_docx)
    lineas = []
    prev_blank = True
    for bloque in iter_bloques(doc):
        if isinstance(bloque, Table):
            lineas.append("")
            lineas.append(tabla_md(bloque))
            lineas.append("")
            prev_blank = True
        else:
            md = parrafo_md(bloque)
            if md == "":
                if not prev_blank:
                    lineas.append("")
                    prev_blank = True
                continue
            if md.startswith("#"):
                if not prev_blank:
                    lineas.append("")
                lineas.append(md)
                lineas.append("")
                prev_blank = True
            else:
                lineas.append(md)
                prev_blank = False
    salida = Path(ruta_docx).with_suffix(".md")
    salida.write_text("\n".join(lineas).strip() + "\n", encoding="utf-8")
    return str(salida)


if __name__ == "__main__":
    entrada = sys.argv[1] if len(sys.argv) > 1 else "docs/Geoportal_Electrico_RD_Investigacion.docx"
    out = convertir(entrada)
    print(f"Markdown generado: {out}")
