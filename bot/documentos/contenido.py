"""
Contenido del menú como lista de líneas con estilo.

Es la única fuente del texto que sale en el Word, el PDF y la imagen. Así los
tres formatos dicen exactamente lo mismo y en el mismo orden (el de los menús
reales del restaurante):

    [logo] GLOTÓN D.C. / RESTAURANTE
    HOY PARRILLADA GLOTÓN (desc) $27.000      ← el primer especial lleva "HOY"
    LASAGNA MIXTA $18.000                     ← los demás: nombre y precio
    MENÚ
    ENTRADAS · PRINCIPIOS
    MENÚ $14.000 … (uno por precio)
    ACOMPAÑAMIENTOS
    pie: domicilio (rojo), pagos, dirección, WhatsApp
"""

import math
from dataclasses import dataclass

from menu import precio_txt, unir_y


@dataclass(frozen=True)
class Linea:
    texto: str
    estilo: str


@dataclass(frozen=True)
class Formato:
    fuente: str
    tam: float               # puntos
    negrita: bool = False
    cursiva: bool = False
    subrayado: bool = False
    color: tuple[int, int, int] = (0, 0, 0)
    antes: float = 0         # espacio antes, en puntos
    espaciado: float = 0     # espacio entre letras, en puntos


CASTELLAR = "Castellar"
BRADLEY = "Bradley Hand ITC"
CALIBRI = "Calibri"
ROJO = (0xE0, 0x00, 0x00)

# Imitan los .docx que usa el restaurante (menu_sep_2026 / menu_fds_febrero_2026).
FORMATO: dict[str, Formato] = {
    "titulo":          Formato(CASTELLAR, 22, subrayado=True),
    "subtitulo":       Formato(BRADLEY, 10, espaciado=2),
    "especial":        Formato(CALIBRI, 15, negrita=True, antes=4),
    "especial_desc":   Formato(CALIBRI, 10, negrita=True),
    "especial_precio": Formato(CALIBRI, 14, negrita=True),
    "menu":            Formato(CASTELLAR, 22, antes=4),
    "seccion":         Formato(CALIBRI, 12, negrita=True, subrayado=True, antes=2),
    "item":            Formato(CALIBRI, 13),
    "desc":            Formato(CALIBRI, 8.5, negrita=True),
    "seccion_acomp":   Formato(CASTELLAR, 13, subrayado=True, antes=6),
    "acomp":           Formato(CALIBRI, 10),
    "pie_rojo":        Formato(CALIBRI, 9, negrita=True, color=ROJO, antes=4),
    "pie":             Formato(CALIBRI, 11, negrita=True, subrayado=True, antes=2),
    "pie_whatsapp":    Formato(CALIBRI, 12, negrita=True, antes=6),
}


def lineas_menu(menu: dict, ajustes: dict) -> list[Linea]:
    L: list[Linea] = [
        Linea(ajustes["nombre"].upper(), "titulo"),
        Linea(ajustes["subtitulo"].upper(), "subtitulo"),
    ]

    for i, e in enumerate(menu.get("especiales", [])):
        nombre = e["nombre"].upper()
        if i == 0:
            L.append(Linea(f"HOY {nombre}", "especial"))
            if e.get("descripcion"):
                L.append(Linea(f"({e['descripcion']})", "especial_desc"))
            L.append(Linea(precio_txt(e["precio"]), "especial_precio"))
        else:
            L.append(Linea(f"{nombre} {precio_txt(e['precio'])}", "especial"))
            if e.get("descripcion"):
                L.append(Linea(f"({e['descripcion']})", "especial_desc"))

    L.append(Linea("MENÚ", "menu"))

    if menu.get("entradas"):
        L.append(Linea("ENTRADAS", "seccion"))
        L += [Linea(f"- {x.upper()}", "item") for x in menu["entradas"]]
    if menu.get("principios"):
        L.append(Linea("PRINCIPIOS", "seccion"))
        L += [Linea(x.upper(), "item") for x in menu["principios"]]

    for s in menu["secciones"]:
        if not s["platos"]:
            continue
        L.append(Linea(f"MENÚ {precio_txt(s['precio'])}", "seccion"))
        for p in s["platos"]:
            L.append(Linea(p["nombre"].upper(), "item"))
            if p.get("descripcion"):
                L.append(Linea(f"({p['descripcion']})", "desc"))

    if menu.get("acompanamientos"):
        L.append(Linea("ACOMPAÑAMIENTOS", "seccion_acomp"))
        L.append(Linea(unir_y(menu["acompanamientos"]).upper() + ".", "acomp"))

    if ajustes.get("desechable"):
        L.append(Linea(f"PARA LLEVAR O DOMICILIO {precio_txt(ajustes['desechable'])} ADICIONAL", "pie_rojo"))
    if ajustes.get("pagos"):
        L.append(Linea(f"PAGOS {ajustes['pagos'].upper()}", "pie"))
    if ajustes.get("direccion"):
        L.append(Linea(ajustes["direccion"].upper(), "pie"))
    if ajustes.get("whatsapp"):
        L.append(Linea(f"PEDIDOS WHATSAPP {ajustes['whatsapp']}", "pie_whatsapp"))
    return L


INTERLINEADO = 1.12


def escala_para_caber(lineas: list[Linea], ancho_pt: float, alto_pt: float) -> float:
    """
    Factor para que el menú llene la columna: agranda las letras si sobra
    espacio (hasta 1.3) y las achica si no cabe (hasta 0.65).
    Es una estimación: ~0.5 × tamaño de ancho promedio por letra.
    """
    alto = 0.0
    for ln in lineas:
        f = FORMATO[ln.estilo]
        por_linea = max(1, int(ancho_pt / (f.tam * 0.5)))
        alto += math.ceil(len(ln.texto) / por_linea) * f.tam * INTERLINEADO * 1.1 + f.antes
    if not alto:
        return 1.0
    escala = alto_pt / alto
    if escala > 1:  # al agrandar, las líneas largas se parten más: ser conservador
        escala = 1 + (escala - 1) * 0.6
    return max(0.65, min(1.3, escala))
