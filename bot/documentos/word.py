"""
Generación del menú en Word (.docx), editable a mano (RN06).

Igual a los modelos del restaurante: hoja carta con el mismo menú dos veces,
lado a lado (para imprimir y cortar), logo + "GLOTÓN D.C." en Castellar,
"RESTAURANTE" en Bradley Hand y el resto en Calibri.
"""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Pt, RGBColor

from config import LOGO_PATH

from .contenido import FORMATO, INTERLINEADO, Linea, escala_para_caber, lineas_menu

ANCHO_HOJA, ALTO_HOJA = Cm(21.59), Cm(27.94)   # carta
MARGEN = Cm(1.0)
COLUMNAS = 2


def _fuente(run, nombre: str) -> None:
    """Asigna la fuente en todos los alfabetos (si no, Word usa otra para tildes)."""
    run.font.name = nombre
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), nombre)


def _espaciado(run, puntos: float) -> None:
    sp = OxmlElement("w:spacing")
    sp.set(qn("w:val"), str(int(puntos * 20)))
    run._element.get_or_add_rPr().append(sp)


def _escribir(parrafo, ln: Linea, escala: float):
    f = FORMATO[ln.estilo]
    parrafo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = parrafo.paragraph_format
    pf.space_before = Pt(f.antes * escala)
    pf.space_after = Pt(0)
    pf.line_spacing = INTERLINEADO
    run = parrafo.add_run(ln.texto)
    _fuente(run, f.fuente)
    run.font.size = Pt(f.tam * escala)
    run.bold, run.italic, run.underline = f.negrita, f.cursiva, f.subrayado
    run.font.color.rgb = RGBColor(*f.color)
    if f.espaciado:
        _espaciado(run, f.espaciado)
    return run


def _llenar_columna(celda, lineas: list[Linea], escala: float) -> None:
    primero = True
    for ln in lineas:
        p = celda.paragraphs[0] if primero else celda.add_paragraph()
        primero = False
        if ln.estilo == "titulo" and LOGO_PATH.exists():
            p.add_run().add_picture(str(LOGO_PATH), height=Pt(36 * escala))
        _escribir(p, ln, escala)


def generar_docx(menu: dict, ajustes: dict, destino: Path) -> Path:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = ANCHO_HOJA, ALTO_HOJA
    sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = MARGEN

    ancho_col = Emu((ANCHO_HOJA - 2 * MARGEN) // COLUMNAS)
    lineas = lineas_menu(menu, ajustes)
    alto_util = Emu(ALTO_HOJA - 2 * MARGEN).pt - 30
    escala = escala_para_caber(lineas, ancho_col.pt - 12, alto_util)

    tabla = doc.add_table(rows=1, cols=COLUMNAS)   # sin bordes (estilo por defecto)
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    tabla.autofit = False
    for celda in tabla.rows[0].cells:
        celda.width = ancho_col
        _llenar_columna(celda, lineas, escala)

    # El párrafo vacío que Word exige después de una tabla: lo más pequeño posible.
    fin = doc.paragraphs[-1] if doc.paragraphs else doc.add_paragraph()
    fin.paragraph_format.space_after = Pt(0)
    for r in fin.runs:
        r.font.size = Pt(1)

    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.save(destino)
    return destino
