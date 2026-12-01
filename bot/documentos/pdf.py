"""
Generación del PDF.

Si LibreOffice está instalado se convierte el mismo .docx (el PDF queda
idéntico al Word). Si no, se dibuja directamente con fpdf2 con el mismo orden.
"""

import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

from fpdf import FPDF

from config import LOGO_PATH
from menu import precio_txt, unir_y

log = logging.getLogger(__name__)

ROJO = (0xB0, 0x1E, 0x1E)
NEGRO = (0x1A, 0x1A, 0x1A)


def _soffice() -> str | None:
    return shutil.which("soffice") or shutil.which("libreoffice")


def convertir_con_libreoffice(docx: Path, destino: Path) -> bool:
    exe = _soffice()
    if not exe:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run(
                [exe, "--headless", f"-env:UserInstallation=file://{tmp}/perfil",
                 "--convert-to", "pdf", "--outdir", tmp, str(docx)],
                check=True, capture_output=True, timeout=120,
            )
        except (subprocess.SubprocessError, OSError) as e:
            log.warning("LibreOffice no pudo convertir el menú: %s", e)
            return False
        generado = Path(tmp) / (docx.stem + ".pdf")
        if not generado.exists():
            return False
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(generado, destino)
    return True


def _txt(pdf: FPDF, texto: str, tam: float, color=NEGRO, estilo="B", antes=0.0):
    if antes:
        pdf.ln(antes)
    pdf.set_font("Helvetica", estilo, tam)
    pdf.set_text_color(*color)
    pdf.multi_cell(0, tam * 0.5, texto, align="C", new_x="LMARGIN", new_y="NEXT")


def dibujar_pdf(menu: dict, ajustes: dict, destino: Path) -> Path:
    pdf = FPDF(format="Letter")
    pdf.set_margins(20, 15, 20)
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()

    if LOGO_PATH.exists():
        pdf.image(str(LOGO_PATH), x=(pdf.w - 40) / 2, w=40)
    _txt(pdf, ajustes["nombre"].upper(), 30, ROJO)
    _txt(pdf, ajustes["subtitulo"].upper(), 13)
    _txt(pdf, "MENÚ", 22, ROJO, antes=3)

    if menu["entradas"]:
        _txt(pdf, "ENTRADAS", 15, ROJO, antes=3)
        for e in menu["entradas"]:
            _txt(pdf, f"- {e.upper()}", 12)

    for s in menu["secciones"]:
        if not s["platos"]:
            continue
        _txt(pdf, f"MENÚ {precio_txt(s['precio'])}", 15, ROJO, antes=5)
        for p in s["platos"]:
            _txt(pdf, p["nombre"].upper(), 12)
            if p.get("descripcion"):
                _txt(pdf, f"({p['descripcion']})", 10, estilo="I")

    if menu["especiales"]:
        _txt(pdf, "ESPECIALES", 15, ROJO, antes=5)
        for e in menu["especiales"]:
            _txt(pdf, f"{e['nombre'].upper()}  {precio_txt(e['precio'])}", 12)
            if e.get("descripcion"):
                _txt(pdf, f"({e['descripcion']})", 10, estilo="I")

    if menu["acompanamientos"]:
        _txt(pdf, "ACOMPAÑAMIENTOS", 15, ROJO, antes=5)
        _txt(pdf, unir_y(menu["acompanamientos"]).upper() + ".", 12)

    if ajustes.get("desechable"):
        _txt(pdf, "POR EL DESECHABLE, PARA LLEVAR O DOMICILIO TIENE UN COSTO "
                  f"ADICIONAL DE {precio_txt(ajustes['desechable'])}", 10, antes=7)
    if ajustes.get("pagos"):
        _txt(pdf, f"PAGOS {ajustes['pagos'].upper()}", 11, antes=3)
    if ajustes.get("direccion"):
        _txt(pdf, ajustes["direccion"].upper(), 11)
    if ajustes.get("whatsapp"):
        _txt(pdf, f"PEDIDOS WHATSAPP {ajustes['whatsapp']}", 12, ROJO, antes=2)

    destino.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(destino))
    return destino


def generar_pdf(menu: dict, ajustes: dict, docx: Path, destino: Path) -> Path:
    if convertir_con_libreoffice(docx, destino):
        return destino
    return dibujar_pdf(menu, ajustes, destino)
