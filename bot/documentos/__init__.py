"""Genera los archivos del menú (imagen, Word y PDF) en output/AAAA-MM-DD/."""

import logging
from pathlib import Path

from config import OUTPUT_DIR

from .imagen import elegir_fondo, generar_imagen
from .pdf import generar_pdf
from .word import generar_docx

log = logging.getLogger(__name__)


def rutas_menu(fecha: str) -> tuple[Path, Path, Path]:
    carpeta = OUTPUT_DIR / fecha
    return (carpeta / f"menu {fecha}.docx", carpeta / f"menu {fecha}.pdf",
            carpeta / f"menu {fecha}.jpg")


def generar_archivos(menu: dict, ajustes: dict) -> tuple[Path, Path, Path]:
    docx, pdf, jpg = rutas_menu(menu["fecha"])
    generar_docx(menu, ajustes, docx)
    generar_pdf(menu, ajustes, docx, pdf)
    try:
        generar_imagen(menu, ajustes, jpg)
    except Exception:  # noqa: BLE001 - sin imagen igual se entregan Word y PDF
        log.exception("No se pudo generar la imagen del menú")
    return docx, pdf, jpg


def regenerar_imagen(menu: dict, ajustes: dict) -> Path:
    """Otra imagen del mismo menú con un fondo distinto."""
    _, _, jpg = rutas_menu(menu["fecha"])
    return generar_imagen(menu, ajustes, jpg, fondo=elegir_fondo())
