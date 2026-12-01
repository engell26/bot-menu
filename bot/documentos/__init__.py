"""Genera los archivos del menú (Word y PDF) en output/AAAA-MM-DD/."""

from pathlib import Path

from config import OUTPUT_DIR

from .pdf import generar_pdf
from .word import generar_docx


def rutas_menu(fecha: str) -> tuple[Path, Path]:
    carpeta = OUTPUT_DIR / fecha
    return carpeta / f"menu {fecha}.docx", carpeta / f"menu {fecha}.pdf"


def generar_archivos(menu: dict, ajustes: dict) -> tuple[Path, Path]:
    docx, pdf = rutas_menu(menu["fecha"])
    generar_docx(menu, ajustes, docx)
    generar_pdf(menu, ajustes, docx, pdf)
    return docx, pdf
