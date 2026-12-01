"""
Persistencia en archivos JSON.

- Catalogo: listas de ítems con ID estable (almuerzos, entradas, ...).
- Ajustes: datos fijos del restaurante que salen en el pie del menú.
- Historial: un archivo JSON por menú generado (data/menus/AAAA-MM-DD.json).

Los menús guardan copias de los nombres (no IDs), así editar o borrar algo
del catálogo nunca daña un menú viejo.
"""

import json
import os
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

from config import DATA_DIR

MAX_TEXTO = 200


class ErrorDatos(ValueError):
    """Error de validación con mensaje listo para mostrar al usuario."""


def normalizar(texto: str) -> str:
    """Clave de comparación: sin tildes, minúsculas y espacios simples."""
    sin_tildes = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return " ".join(sin_tildes.lower().split())


def limpiar(texto: str | None) -> str:
    """Quita caracteres de control y espacios de sobra; limita la longitud."""
    if not texto:
        return ""
    texto = "".join(c for c in texto if c.isprintable() or c == " ")
    return " ".join(texto.split())[:MAX_TEXTO]


def leer_json(ruta: Path, default: Any) -> Any:
    try:
        with open(ruta, encoding="utf-8") as f:
            contenido = f.read()
        return json.loads(contenido) if contenido.strip() else default
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def escribir_json(ruta: Path, datos: Any) -> None:
    """Escritura atómica: archivo temporal + replace."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".tmp", dir=ruta.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(datos, f, indent=2, ensure_ascii=False)
        os.replace(tmp, ruta)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# --------------------------------------------------------------------------- #
# Catálogo
# --------------------------------------------------------------------------- #

class Catalogo:
    """
    Lista de ítems {id, nombre, ...extra}. Los IDs son estables: no se
    reindexan al borrar, para que los botones de Telegram no apunten a otro ítem.
    """

    def __init__(self, archivo: str, semilla: list[dict] | None = None):
        self.ruta = DATA_DIR / archivo
        self.semilla = semilla or []

    def _cargar(self) -> list[dict]:
        if not self.ruta.exists():
            datos = [dict(it, id=i) for i, it in enumerate(self.semilla, 1)]
            if datos:
                escribir_json(self.ruta, datos)
            return datos
        return leer_json(self.ruta, [])

    def todos(self) -> list[dict]:
        return sorted(self._cargar(), key=lambda d: normalizar(d["nombre"]))

    def obtener(self, id_: int) -> dict | None:
        return next((d for d in self._cargar() if d["id"] == id_), None)

    def buscar_por_nombre(self, nombre: str) -> dict | None:
        clave = normalizar(nombre)
        return next((d for d in self._cargar() if normalizar(d["nombre"]) == clave), None)

    def crear(self, nombre: str, **extra) -> dict:
        nombre = limpiar(nombre)
        if not nombre:
            raise ErrorDatos("El nombre no puede estar vacío.")
        datos = self._cargar()
        if any(normalizar(d["nombre"]) == normalizar(nombre) for d in datos):
            # RN02: sin duplicados en el catálogo
            raise ErrorDatos(f"Ya existe «{nombre}» en el catálogo.")
        nuevo = {"id": max((d["id"] for d in datos), default=0) + 1, "nombre": nombre, **extra}
        datos.append(nuevo)
        escribir_json(self.ruta, datos)
        return nuevo

    def actualizar(self, id_: int, **cambios) -> dict:
        datos = self._cargar()
        item = next((d for d in datos if d["id"] == id_), None)
        if item is None:
            raise ErrorDatos("Ese ítem ya no existe.")
        if "nombre" in cambios:
            nombre = limpiar(cambios["nombre"])
            if not nombre:
                raise ErrorDatos("El nombre no puede estar vacío.")
            if any(d["id"] != id_ and normalizar(d["nombre"]) == normalizar(nombre) for d in datos):
                raise ErrorDatos(f"Ya existe «{nombre}» en el catálogo.")
            cambios["nombre"] = nombre
        item.update(cambios)
        escribir_json(self.ruta, datos)
        return item

    def eliminar(self, id_: int) -> bool:
        datos = self._cargar()
        restantes = [d for d in datos if d["id"] != id_]
        if len(restantes) == len(datos):
            return False
        escribir_json(self.ruta, restantes)
        return True


# Datos iniciales tomados de los menús reales del restaurante (nov/dic 2026).
def _nombres(*nombres: str) -> list[dict]:
    return [{"nombre": n} for n in nombres]


almuerzos = Catalogo("almuerzos.json", [
    {"nombre": n, "descripcion": d} for n, d in [
        ("Carne asada", ""), ("Carne en bistec", ""),
        ("Cerdito a la plancha", ""), ("Cerdito en bistec", ""), ("Cerdito BBQ", ""),
        ("Cerdito en salsa de duraznos", ""), ("Cerdito en salsa de piña y canela", ""),
        ("Hígado guisado con papa y arveja", ""), ("Hígado encebollado", ""),
        ("Callo sudado", ""), ("Arroz mixto", ""),
        ("Pechuga a la plancha", ""), ("Pechuga gratinada", ""),
        ("Parrillada tres carnes", "res, cerdo y pechuga"),
        ("Pierna pernil dorada", ""), ("Pierna pernil teriyaki", ""),
        ("Sobrebarriga dorada", ""), ("Churrasco", ""),
    ]
])

# dias: 0=lunes ... 6=domingo. Se sugieren automáticamente esos días (RN03).
# precio = último precio usado; el bot lo confirma cada vez.
especiales = Catalogo("especiales.json", [
    {"nombre": "Parrillada Glotón",
     "descripcion": "res, cerdo, pechuga, chicharrón, chorizo, papa frita, maduro y guacamole",
     "precio": 27000, "dias": [5, 6]},
    {"nombre": "Bandeja paisa", "descripcion": "", "precio": 26000, "dias": [5]},
    {"nombre": "Frijolada", "descripcion": "", "precio": 0, "dias": [5]},
    {"nombre": "Costillas BBQ", "descripcion": "", "precio": 24000, "dias": []},
    {"nombre": "Mojarra frita", "descripcion": "", "precio": 23000, "dias": []},
])

entradas = Catalogo("entradas.json", _nombres(
    "Sopa de ajiaco", "Sopa de patacón", "Sopa de mute", "Sopa de arracacha", "Sopa de sancocho",
    "Sopa de pasta", "Cuchuco de maíz", "Crema de pollo", "Crema de apio", "Crema de tomate",
    "Spaghetti bolognesa", "Spaghetti en salsa de maíz", "Macarrones al horno",
    "Frijoles estofados", "Arroz con leche", "Peto dulce",
))

principios = Catalogo("principios.json", _nombres(
    "Macarrones en salsa bolognesa", "Spaghetti bolognesa", "Spaghetti napolitano",
    "Garbanzos", "Lentejas", "Ahuyama con arvejas", "Coliflor en salsa de cerveza",
    "Torta de zanahoria",
))

acompanamientos = Catalogo("acompanamientos.json", _nombres(
    "Arroz", "Papa", "Maduro", "Plátano", "Ensalada",
))

CATALOGOS: dict[str, Catalogo] = {
    "alm": almuerzos,
    "esp": especiales,
    "ent": entradas,
    "pri": principios,
    "aco": acompanamientos,
}


# --------------------------------------------------------------------------- #
# Ajustes del restaurante
# --------------------------------------------------------------------------- #

AJUSTES_DEFAULT = {
    "nombre": "GLOTÓN D.C.",
    "subtitulo": "RESTAURANTE",
    "desechable": 1500,
    "pagos": "NEQUI-DAVIPLATA 3144235079",
    "direccion": "CALLE 70ª # 86ª - 18",
    "whatsapp": "311 275 67 75",
}

ETIQUETAS_AJUSTES = {
    "nombre": "Nombre del restaurante",
    "subtitulo": "Subtítulo",
    "desechable": "Costo del desechable",
    "pagos": "Pagos",
    "direccion": "Dirección",
    "whatsapp": "WhatsApp de pedidos",
}


class Ajustes:
    def __init__(self, archivo: str = "ajustes.json"):
        self.ruta = DATA_DIR / archivo

    def todos(self) -> dict:
        return {**AJUSTES_DEFAULT, **leer_json(self.ruta, {})}

    def cambiar(self, clave: str, valor: Any) -> None:
        if clave not in AJUSTES_DEFAULT:
            raise ErrorDatos("Ajuste desconocido.")
        datos = leer_json(self.ruta, {})
        datos[clave] = valor
        escribir_json(self.ruta, datos)


ajustes = Ajustes()


# --------------------------------------------------------------------------- #
# Historial de menús (RN01: uno por día; regenerar reemplaza el del día)
# --------------------------------------------------------------------------- #

class Historial:
    def __init__(self, carpeta: str = "menus"):
        self.dir = DATA_DIR / carpeta

    def _ruta(self, fecha: str) -> Path:
        return self.dir / f"{fecha}.json"

    def obtener(self, fecha: str) -> dict | None:
        return leer_json(self._ruta(fecha), None)

    def guardar(self, menu: dict) -> None:
        escribir_json(self._ruta(menu["fecha"]), menu)

    def fechas(self, limite: int = 15) -> list[str]:
        if not self.dir.exists():
            return []
        return sorted((p.stem for p in self.dir.glob("*.json")), reverse=True)[:limite]

    def ultimo(self, antes_de: str | None = None, fin_de_semana: bool | None = None) -> dict | None:
        """Último menú antes de una fecha; opcionalmente solo de entre semana o de fin de semana."""
        from datetime import date
        for fecha in self.fechas(limite=1000):
            if antes_de is not None and fecha >= antes_de:
                continue
            if fin_de_semana is not None and (date.fromisoformat(fecha).weekday() >= 5) != fin_de_semana:
                continue
            return self.obtener(fecha)
        return None


historial = Historial()
