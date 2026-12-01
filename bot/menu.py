"""
Modelo del menú del día y utilidades de formato.

Un menú es un dict serializable a JSON:

    {
      "fecha": "2026-12-01",
      "secciones": [                       # una por precio del día
        {"precio": 13000, "platos": [{"nombre": "...", "descripcion": "..."}]},
      ],
      "especiales": [{"nombre": "...", "descripcion": "...", "precio": 25000}],   # "HOY ..."
      "entradas": ["Sopa de ajiaco", ...],
      "principios": ["Lentejas", ...],                                        # opcional
      "acompanamientos": ["Arroz", ...],
    }
"""

import re
from datetime import date

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
DIAS_CORTOS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def menu_vacio(fecha: date) -> dict:
    return {
        "fecha": fecha.isoformat(),
        "secciones": [],
        "especiales": [],
        "entradas": [],
        "principios": [],
        "acompanamientos": [],
    }


def precio_txt(valor: int) -> str:
    """13000 -> '$13.000'"""
    return "$" + f"{int(valor):,}".replace(",", ".")


def fecha_larga(fecha_iso: str) -> str:
    """'2026-12-01' -> 'Martes 1 de diciembre de 2026'"""
    f = date.fromisoformat(fecha_iso)
    return f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month - 1]} de {f.year}"


def parse_precio(texto: str) -> int | None:
    """
    Acepta '13000', '13.000', '$13.000', '13k' o '13' (se entiende en miles).
    Devuelve None si no es un precio válido.
    """
    t = texto.strip().lower().replace("$", "").replace(" ", "")
    miles = t.endswith("k") or t.endswith("mil")
    t = t.removesuffix("mil").removesuffix("k")
    t = t.replace(".", "").replace(",", "")
    if not t.isdigit():
        return None
    valor = int(t)
    if miles or valor < 1000:
        valor *= 1000
    return valor if 0 < valor <= 1_000_000 else None


def parse_lista_precios(texto: str) -> list[int] | None:
    """'13000 15000 17.000' o '13, 15, 17' -> [13000, 15000, 17000] (ordenados, sin repetir)."""
    partes = [p for p in re.split(r"[\s,;/\-]+", texto.strip()) if p]
    # '13.000, 15.000' se separa bien; '13,000' sería ambiguo y se lee como 13 y 000.
    precios = []
    for p in partes:
        valor = parse_precio(p)
        if valor is None:
            return None
        precios.append(valor)
    unicos = sorted(set(precios))
    return unicos or None


def unir_y(items: list[str]) -> str:
    """['a','b','c'] -> 'a, b y c'"""
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " y " + items[-1]


def menu_tiene_platos(menu: dict) -> bool:
    return any(s["platos"] for s in menu["secciones"]) or bool(menu["especiales"])


def resumen_texto(menu: dict) -> str:
    """Vista previa del menú para el chat."""
    lineas = [f"📋 MENÚ · {fecha_larga(menu['fecha'])}", ""]

    if menu["especiales"]:
        lineas.append("⭐ ESPECIALES")
        for e in menu["especiales"]:
            desc = f" ({e['descripcion']})" if e.get("descripcion") else ""
            lineas.append(f"  • HOY {e['nombre']}{desc} — {precio_txt(e['precio'])}")
        lineas.append("")

    for titulo, campo in (("🥣 ENTRADAS", "entradas"), ("🍝 PRINCIPIOS", "principios")):
        if menu.get(campo):
            lineas.append(titulo)
            lineas += [f"  • {e}" for e in menu[campo]]
            lineas.append("")

    for s in menu["secciones"]:
        lineas.append(f"🍽 MENÚ {precio_txt(s['precio'])}")
        if s["platos"]:
            for p in s["platos"]:
                desc = f" ({p['descripcion']})" if p.get("descripcion") else ""
                lineas.append(f"  • {p['nombre']}{desc}")
        else:
            lineas.append("  (sin almuerzos)")
        lineas.append("")

    if menu["acompanamientos"]:
        lineas.append("🍚 ACOMPAÑAMIENTOS")
        lineas.append("  " + unir_y(menu["acompanamientos"]))

    return "\n".join(lineas).strip()
