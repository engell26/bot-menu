"""
Generación del menú en Word (.docx), editable a mano (RN06).

Formato provisional basado en 'resources/menu 12-02-2026.docx':
encabezado, entradas, un bloque por precio, especiales, acompañamientos y pie.
Se ajustará con los ejemplos reales de las últimas semanas.
"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

from config import LOGO_PATH
from menu import precio_txt, unir_y

FUENTE = "Arial"
COLOR_TITULO = RGBColor(0xB0, 0x1E, 0x1E)
COLOR_TEXTO = RGBColor(0x1A, 0x1A, 0x1A)


def _parrafo(doc, texto: str, tam: float = 12, negrita: bool = True,
             color: RGBColor = COLOR_TEXTO, antes: float = 0, despues: float = 2,
             italica: bool = False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(antes)
    p.paragraph_format.space_after = Pt(despues)
    run = p.add_run(texto)
    run.bold = negrita
    run.italic = italica
    run.font.name = FUENTE
    run.font.size = Pt(tam)
    run.font.color.rgb = color
    return p


def generar_docx(menu: dict, ajustes: dict, destino: Path) -> Path:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.59), Cm(27.94)  # carta
    sec.top_margin = sec.bottom_margin = Cm(1.5)
    sec.left_margin = sec.right_margin = Cm(2)

    # Encabezado
    if LOGO_PATH.exists():
        doc.add_picture(str(LOGO_PATH), width=Cm(4))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    _parrafo(doc, ajustes["nombre"].upper(), 30, color=COLOR_TITULO, despues=0)
    _parrafo(doc, ajustes["subtitulo"].upper(), 13, despues=6)
    _parrafo(doc, "MENÚ", 22, color=COLOR_TITULO, despues=8)

    # Entradas
    if menu["entradas"]:
        _parrafo(doc, "ENTRADAS", 15, color=COLOR_TITULO, antes=4)
        for e in menu["entradas"]:
            _parrafo(doc, f"- {e.upper()}", 12)

    # Un bloque por precio
    for s in menu["secciones"]:
        if not s["platos"]:
            continue
        _parrafo(doc, f"MENÚ {precio_txt(s['precio'])}", 15, color=COLOR_TITULO, antes=10)
        for p in s["platos"]:
            _parrafo(doc, p["nombre"].upper(), 12, despues=0 if p.get("descripcion") else 2)
            if p.get("descripcion"):
                _parrafo(doc, f"({p['descripcion']})", 10, negrita=False, italica=True)

    # Especiales: cada uno con su precio
    if menu["especiales"]:
        _parrafo(doc, "ESPECIALES", 15, color=COLOR_TITULO, antes=10)
        for e in menu["especiales"]:
            _parrafo(doc, f"{e['nombre'].upper()}  {precio_txt(e['precio'])}", 12,
                     despues=0 if e.get("descripcion") else 2)
            if e.get("descripcion"):
                _parrafo(doc, f"({e['descripcion']})", 10, negrita=False, italica=True)

    # Acompañamientos
    if menu["acompanamientos"]:
        _parrafo(doc, "ACOMPAÑAMIENTOS", 15, color=COLOR_TITULO, antes=10)
        _parrafo(doc, unir_y(menu["acompanamientos"]).upper() + ".", 12)

    # Pie
    if ajustes.get("desechable"):
        _parrafo(doc, "POR EL DESECHABLE, PARA LLEVAR O DOMICILIO TIENE UN COSTO "
                      f"ADICIONAL DE {precio_txt(ajustes['desechable'])}", 10, antes=14)
    if ajustes.get("pagos"):
        _parrafo(doc, f"PAGOS {ajustes['pagos'].upper()}", 11, antes=6, despues=0)
    if ajustes.get("direccion"):
        _parrafo(doc, ajustes["direccion"].upper(), 11, despues=0)
    if ajustes.get("whatsapp"):
        _parrafo(doc, f"PEDIDOS WHATSAPP {ajustes['whatsapp']}", 12, color=COLOR_TITULO, antes=4)

    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.save(destino)
    return destino
