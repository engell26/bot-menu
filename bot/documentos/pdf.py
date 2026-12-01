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

from .contenido import FORMATO, lineas_menu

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
    pdf = FPDF(format="Letter")
    pdf.set_margins(20, 15, 20)
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    pdf.set_text_color(0, 0, 0)

    lineas = lineas_menu(menu, ajustes)
    if LOGO_PATH.exists():
        pdf.image(str(LOGO_PATH), x=(pdf.w - 50) / 2, w=50)
        lineas = [ln for ln in lineas if ln.estilo not in ("titulo", "subtitulo")]

    for ln in lineas:
        tam, negrita, cursiva, antes = FORMATO[ln.estilo]
        if antes:
            pdf.ln(antes * 0.35)  # pt -> mm
        pdf.set_font("Helvetica", ("B" if negrita else "") + ("I" if cursiva else ""), tam)
        pdf.multi_cell(0, tam * 0.45, ln.texto, align="C", new_x="LMARGIN", new_y="NEXT")

    destino.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(destino))
    return destino


def generar_pdf(menu: dict, ajustes: dict, docx: Path, destino: Path) -> Path:
    if convertir_con_libreoffice(docx, destino):
        return destino
    return dibujar_pdf(menu, ajustes, destino)
