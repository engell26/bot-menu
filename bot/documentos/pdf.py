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

from .contenido import FORMATO, INTERLINEADO, escala_para_caber, lineas_menu

log = logging.getLogger(__name__)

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


def dibujar_pdf(menu: dict, ajustes: dict, destino: Path) -> Path:
    """
    Respaldo sin LibreOffice: mismo contenido y misma hoja (dos copias lado a
    lado), con las fuentes básicas del PDF (Times para Castellar, Helvetica para el resto).
    """
    pdf = FPDF(format="Letter", unit="pt")
    pdf.set_auto_page_break(False)
    pdf.add_page()
    margen = 28.35  # 1 cm
    ancho_col = (pdf.w - 2 * margen) / 2
    lineas = lineas_menu(menu, ajustes)
    escala = escala_para_caber(lineas, ancho_col - 12, pdf.h - 2 * margen - 30)

    for col in range(2):
        x0 = margen + col * ancho_col
        pdf.set_left_margin(x0 + 4)
        pdf.set_right_margin(pdf.w - x0 - ancho_col + 4)
        pdf.set_xy(x0 + 4, margen)
        for ln in lineas:
            f = FORMATO[ln.estilo]
            tam = f.tam * escala
            pdf.ln(f.antes * escala)
            if ln.estilo == "titulo" and LOGO_PATH.exists():
                alto = 36 * escala
                pdf.image(str(LOGO_PATH), x=x0 + ancho_col / 2 - alto * 0.47, h=alto)
            familia = "Times" if f.fuente == "Castellar" else "Helvetica"
            estilo = ("B" if f.negrita or familia == "Times" else "") + ("I" if f.cursiva else "") \
                + ("U" if f.subrayado else "")
            pdf.set_font(familia, estilo, tam)
            pdf.set_text_color(*f.color)
            pdf.multi_cell(0, tam * INTERLINEADO * 1.05, ln.texto, align="C", new_x="LMARGIN", new_y="NEXT")

    destino.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(destino))
    return destino


def generar_pdf(menu: dict, ajustes: dict, docx: Path, destino: Path) -> Path:
    if convertir_con_libreoffice(docx, destino):
        return destino
    return dibujar_pdf(menu, ajustes, destino)
