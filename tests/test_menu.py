from datetime import date

import pytest

from menu import parse_lista_precios, parse_precio, precio_txt, unir_y
from storage import Catalogo, ErrorDatos


@pytest.mark.parametrize("texto,esperado", [
    ("13000", 13000), ("13.000", 13000), ("$13.000", 13000), ("13", 13000),
    ("13k", 13000), ("13 mil", 13000), ("1500", 1500), ("abc", None), ("0", None),
])
def test_parse_precio(texto, esperado):
    assert parse_precio(texto) == esperado


def test_parse_lista_precios():
    assert parse_lista_precios("17000 13000, 15.000") == [13000, 15000, 17000]
    assert parse_lista_precios("13 15 17 21") == [13000, 15000, 17000, 21000]
    assert parse_lista_precios("13 hola") is None


def test_formatos():
    assert precio_txt(21000) == "$21.000"
    assert unir_y(["Arroz", "Maduro", "Ensalada"]) == "Arroz, Maduro y Ensalada"


def test_catalogo_sin_duplicados_e_ids_estables():
    cat = Catalogo("prueba.json")
    a = cat.crear("Pollo frito")
    b = cat.crear("Churrasco")
    with pytest.raises(ErrorDatos):
        cat.crear("  pollo   FRITO ")  # RN02
    cat.eliminar(a["id"])
    assert cat.obtener(b["id"])["nombre"] == "Churrasco"  # el ID no cambia
    assert cat.crear("Trucha")["id"] == 3


def test_documentos(tmp_path):
    from documentos.pdf import dibujar_pdf
    from documentos.word import generar_docx
    from storage import AJUSTES_DEFAULT
    from docx import Document

    menu = {
        "fecha": date(2026, 12, 5).isoformat(),
        "secciones": [{"precio": 13000, "platos": [{"nombre": "Gulash de res", "descripcion": ""}]},
                      {"precio": 17000, "platos": [{"nombre": "Parrillada tres carnes",
                                                    "descripcion": "res, cerdo y pechuga"}]}],
        "especiales": [{"nombre": "Bandeja paisa", "descripcion": "", "precio": 25000}],
        "entradas": ["Sancocho de pescado"],
        "acompanamientos": ["Arroz", "Maduro", "Ensalada"],
    }
    docx = generar_docx(menu, AJUSTES_DEFAULT, tmp_path / "m.docx")
    texto = "\n".join(p.text for p in Document(docx).paragraphs)
    for esperado in ["MENÚ $13.000", "GULASH DE RES", "(res, cerdo y pechuga)", "BANDEJA PAISA  $25.000",
                     "ARROZ, MADURO Y ENSALADA.", "$1.500", "PEDIDOS WHATSAPP 311 275 67 75"]:
        assert esperado in texto
    pdf = dibujar_pdf(menu, AJUSTES_DEFAULT, tmp_path / "m.pdf")
    assert pdf.read_bytes().startswith(b"%PDF")
