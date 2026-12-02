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
        "especiales": [{"nombre": "Bandeja paisa", "descripcion": "", "precio": 25000},
                       {"nombre": "Mojarra frita", "descripcion": "", "precio": 23000}],
        "entradas": ["Sancocho de pescado"],
        "principios": ["Lentejas"],
        "acompanamientos": ["Arroz", "Maduro", "Ensalada"],
    }
    docx = generar_docx(menu, AJUSTES_DEFAULT, tmp_path / "m.docx")
    tabla = Document(docx).tables[0]
    izquierda, derecha = (c.text for c in tabla.rows[0].cells)
    assert izquierda == derecha  # dos copias iguales lado a lado
    texto = izquierda
    esperado = ["GLOTÓN D.C.", "RESTAURANTE", "HOY BANDEJA PAISA", "$25.000", "MOJARRA FRITA $23.000",
                "MENÚ",
                "ENTRADAS", "- SANCOCHO DE PESCADO", "PRINCIPIOS", "LENTEJAS",
                "MENÚ $13.000", "GULASH DE RES", "MENÚ $17.000", "PARRILLADA TRES CARNES",
                "(res, cerdo y pechuga)", "ACOMPAÑAMIENTOS", "ARROZ, MADURO Y ENSALADA.",
                "PARA LLEVAR O DOMICILIO $1.500 ADICIONAL", "PAGOS NEQUI-DAVIPLATA 3144235079",
                "CALLE 70ª # 86ª - 18", "PEDIDOS WHATSAPP 311 275 67 75"]
    assert texto.split("\n") == esperado
    pdf = dibujar_pdf(menu, AJUSTES_DEFAULT, tmp_path / "m.pdf")
    assert pdf.read_bytes().startswith(b"%PDF")


def test_imagen_cabe_con_menu_largo(tmp_path):
    from PIL import Image
    from documentos.imagen import H, W, generar_imagen
    from storage import AJUSTES_DEFAULT
    platos = [{"nombre": f"Plato número {i} con nombre bastante largo", "descripcion": "con algo"}
              for i in range(6)]
    menu = {"fecha": "2026-12-05", "especiales": [{"nombre": "Parrillada Glotón", "descripcion": "x " * 30,
                                                   "precio": 27000}],
            "entradas": ["Sopa"] * 4, "principios": ["Lentejas"] * 3,
            "secciones": [{"precio": p, "platos": platos} for p in (14000, 17000, 20000, 25000)],
            "acompanamientos": ["Arroz", "Papa"]}
    ruta = generar_imagen(menu, AJUSTES_DEFAULT, tmp_path / "m.jpg")
    assert Image.open(ruta).size == (W, H)
