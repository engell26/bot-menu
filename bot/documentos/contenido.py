"""
Contenido del menú como lista de líneas con estilo.

Es la única fuente del texto que sale en el Word, el PDF y la imagen. Así los
tres formatos dicen exactamente lo mismo y en el mismo orden:

    GLOTÓN D.C. / RESTAURANTE
    HOY <especial> (descripción) $precio      ← uno por especial
    MENÚ
    ENTRADAS · PRINCIPIOS
    MENÚ $14.000 … (uno por precio)
    ACOMPAÑAMIENTOS
    pie: domicilio, pagos, dirección, WhatsApp
"""

from dataclasses import dataclass
from typing import Literal

from menu import precio_txt, unir_y

Estilo = Literal["titulo", "subtitulo", "especial", "especial_desc", "especial_precio",
                 "menu", "seccion", "item", "desc", "pie", "pie_fuerte"]


@dataclass(frozen=True)
class Linea:
    texto: str
    estilo: Estilo


def lineas_menu(menu: dict, ajustes: dict) -> list[Linea]:
    L: list[Linea] = [
        Linea(ajustes["nombre"].upper(), "titulo"),
        Linea(ajustes["subtitulo"].upper(), "subtitulo"),
    ]

    for e in menu.get("especiales", []):
        L.append(Linea(f"HOY {e['nombre'].upper()}", "especial"))
        if e.get("descripcion"):
            L.append(Linea(f"({e['descripcion']})", "especial_desc"))
        L.append(Linea(precio_txt(e["precio"]), "especial_precio"))

    L.append(Linea("MENÚ", "menu"))

    for titulo, campo in (("ENTRADAS", "entradas"), ("PRINCIPIOS", "principios")):
        if menu.get(campo):
            L.append(Linea(titulo, "seccion"))
            L += [Linea(f"- {x.upper()}", "item") for x in menu[campo]]

    for s in menu["secciones"]:
        if not s["platos"]:
            continue
        L.append(Linea(f"MENÚ {precio_txt(s['precio'])}", "seccion"))
        for p in s["platos"]:
            L.append(Linea(p["nombre"].upper(), "item"))
            if p.get("descripcion"):
                L.append(Linea(f"({p['descripcion']})", "desc"))

    if menu.get("acompanamientos"):
        L.append(Linea("ACOMPAÑAMIENTOS", "seccion"))
        L.append(Linea(unir_y(menu["acompanamientos"]).upper() + ".", "item"))

    if ajustes.get("desechable"):
        L.append(Linea(f"PARA LLEVAR O DOMICILIO {precio_txt(ajustes['desechable'])} ADICIONAL", "pie_fuerte"))
    if ajustes.get("pagos"):
        L.append(Linea(f"PAGOS {ajustes['pagos'].upper()}", "pie"))
    if ajustes.get("direccion"):
        L.append(Linea(ajustes["direccion"].upper(), "pie"))
    if ajustes.get("whatsapp"):
        L.append(Linea(f"PEDIDOS WHATSAPP {ajustes['whatsapp']}", "pie_fuerte"))
    return L


# Tamaño (pt), negrita, cursiva y espacio antes (pt) de cada estilo.
# Lo comparten el Word y el PDF.
FORMATO: dict[str, tuple[float, bool, bool, float]] = {
    "titulo":          (30, True, False, 0),
    "subtitulo":       (13, True, False, 0),
    "especial":        (16, True, False, 8),
    "especial_desc":   (10, False, True, 0),
    "especial_precio": (15, True, False, 0),
    "menu":            (24, True, False, 10),
    "seccion":         (15, True, False, 8),
    "item":            (12, False, False, 0),
    "desc":            (10, False, True, 0),
    "pie":             (11, True, False, 2),
    "pie_fuerte":      (12, True, False, 8),
}
