"""
Generación del menú en Word (.docx), editable a mano (RN06).

Blanco y negro, centrado, con la estructura de los menús reales.
Si existe data/logo.png se pone arriba en lugar del nombre en texto.
"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

from config import LOGO_PATH

from .contenido import FORMATO, lineas_menu

FUENTE = "Arial"
NEGRO = RGBColor(0, 0, 0)


def generar_docx(menu: dict, ajustes: dict, destino: Path) -> Path:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.59), Cm(27.94)  # carta
    sec.top_margin = sec.bottom_margin = Cm(1.5)
    sec.left_margin = sec.right_margin = Cm(2)

    lineas = lineas_menu(menu, ajustes)
    if LOGO_PATH.exists():
        doc.add_picture(str(LOGO_PATH), width=Cm(5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        lineas = [ln for ln in lineas if ln.estilo not in ("titulo", "subtitulo")]

    for ln in lineas:
        tam, negrita, cursiva, antes = FORMATO[ln.estilo]
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(antes)
        p.paragraph_format.space_after = Pt(1)
        run = p.add_run(ln.texto)
        run.bold, run.italic = negrita, cursiva
        run.font.name = FUENTE
        run.font.size = Pt(tam)
        run.font.color.rgb = NEGRO

    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.save(destino)
    return destino
