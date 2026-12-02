"""
Imagen del menú para WhatsApp / redes.

Toma uno de los fondos del restaurante (data/fondos/*.jpg|png, hechos con IA
o a mano) y le pone encima un pergamino con el menú del día. El texto sale de
documentos/contenido.py, el mismo del Word, así que precios, Nequi y
dirección siempre quedan exactos (la IA nunca escribe texto).

Si no hay fondos, usa un degradado sencillo para que el bot siempre funcione.
"""

import json
import random
import shutil
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import DATA_DIR

from .contenido import Linea, lineas_menu

FONDOS_DIR = DATA_DIR / "fondos"
EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp"}
W, H = 1080, 1620  # 2:3, como las imágenes que ya usa el restaurante

AZUL = (27, 42, 74)
DORADO = (201, 162, 74)
DORADO_CLARO = (240, 205, 120)
CREMA = (252, 246, 232)
ROJO = (198, 40, 40)
BLANCO = (255, 255, 255)


# --------------------------------------------------------------------------- #
# Fuentes: se buscan en el sistema (deploy/instalar_fuentes.sh instala Cinzel)
# --------------------------------------------------------------------------- #

@lru_cache(maxsize=None)
def _archivo_fuente(*candidatas: str) -> str | None:
    """Ruta del primer patrón de fontconfig cuya familia exista de verdad."""
    if not shutil.which("fc-match"):
        return None
    for patron in candidatas:
        familia = patron.split(":")[0].lower()
        try:
            r = subprocess.run(["fc-match", "-f", "%{family}|%{file}", patron],
                               capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return None
        fam, _, archivo = r.stdout.partition("|")
        if archivo and familia in fam.lower():
            return archivo
    return None


FUENTES = {
    "titulo": ("Cinzel:bold", "Castellar", "DejaVu Serif:bold", "Liberation Serif:bold"),
    "serif": ("Cinzel", "DejaVu Serif", "Liberation Serif"),
    "serif_bold": ("Cinzel:bold", "DejaVu Serif:bold", "Liberation Serif:bold"),
    "cursiva": ("DejaVu Serif:italic", "Liberation Serif:italic"),
    "sans_bold": ("Carlito:bold", "Calibri:bold", "DejaVu Sans:bold", "Liberation Sans:bold"),
}


@lru_cache(maxsize=None)
def fuente(tipo: str, tam: int) -> ImageFont.FreeTypeFont:
    archivo = _archivo_fuente(*FUENTES[tipo])
    if archivo:
        return ImageFont.truetype(archivo, tam)
    return ImageFont.load_default(size=tam)


# --------------------------------------------------------------------------- #
# Fondos
# --------------------------------------------------------------------------- #

def listar_fondos() -> list[Path]:
    if not FONDOS_DIR.exists():
        return []
    return sorted(p for p in FONDOS_DIR.iterdir() if p.suffix.lower() in EXTENSIONES)


def elegir_fondo(excluir: str | None = None) -> Path | None:
    """Fondo al azar, evitando repetir el último usado."""
    fondos = listar_fondos()
    if not fondos:
        return None
    registro = FONDOS_DIR / ".ultimo.json"
    try:
        ultimo = json.loads(registro.read_text()).get("ultimo")
    except (OSError, ValueError):
        ultimo = None
    opciones = [f for f in fondos if f.name not in {ultimo, excluir}] or fondos
    elegido = random.choice(opciones)
    try:
        registro.write_text(json.dumps({"ultimo": elegido.name}))
    except OSError:
        pass
    return elegido


def _cubrir(img: Image.Image) -> Image.Image:
    """Escala y recorta al centro para llenar W×H (como 'object-fit: cover')."""
    escala = max(W / img.width, H / img.height)
    img = img.resize((round(img.width * escala), round(img.height * escala)), Image.LANCZOS)
    x, y = (img.width - W) // 2, (img.height - H) // 2
    return img.crop((x, y, x + W, y + H))


def _fondo_por_defecto() -> Image.Image:
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(250 - 40 * t), int(214 - 60 * t), int(140 - 70 * t)))
    return img


# --------------------------------------------------------------------------- #
# Bloques de texto
# --------------------------------------------------------------------------- #

@dataclass
class Bloque:
    alto: int
    dibujar: callable  # (draw, img, y) -> None


def _partir(texto: str, f: ImageFont.FreeTypeFont, ancho_max: int) -> list[str]:
    palabras, lineas, actual = texto.split(), [], ""
    for p in palabras:
        prueba = f"{actual} {p}".strip()
        if f.getlength(prueba) <= ancho_max or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)
    return lineas


class Disenador:
    """Convierte las líneas del menú en bloques dibujables a una escala dada."""

    def __init__(self, x0: int, x1: int, escala: float):
        self.x0, self.x1, self.s = x0, x1, escala
        self.cx = (x0 + x1) // 2
        self.ancho = x1 - x0 - int(70 * escala)

    def t(self, n: float) -> int:
        return max(8, round(n * self.s))

    def texto(self, texto: str, tipo: str, tam: float, color=AZUL, espacio: float = 1.12) -> Bloque:
        f = fuente(tipo, self.t(tam))
        lineas = _partir(texto, f, self.ancho)
        alto_linea = round(f.size * espacio)

        def dibujar(d: ImageDraw.ImageDraw, img, y):
            for i, ln in enumerate(lineas):
                d.text((self.cx, y + i * alto_linea), ln, font=f, fill=color, anchor="mt")
        return Bloque(alto_linea * len(lineas), dibujar)

    def pastilla(self, texto: str, tam: float, fondo, color, tipo="serif_bold",
                 lineas_doradas: bool = False, cinta: bool = False) -> Bloque:
        f = fuente(tipo, self.t(tam))
        pad_x, pad_y = self.t(28), self.t(9)
        ancho_txt = min(f.getlength(texto), self.ancho)
        alto = f.size + 2 * pad_y

        def dibujar(d: ImageDraw.ImageDraw, img, y):
            x0, x1 = self.cx - ancho_txt / 2 - pad_x, self.cx + ancho_txt / 2 + pad_x
            if lineas_doradas:
                yl = y + alto / 2
                d.line([(self.x0 + self.t(30), yl), (x0 - 8, yl)], fill=DORADO, width=self.t(3))
                d.line([(x1 + 8, yl), (self.x1 - self.t(30), yl)], fill=DORADO, width=self.t(3))
            if cinta:  # puntas de cinta, como los banners rojos
                m = alto / 2
                d.polygon([(x0 - m, y + m), (x0, y), (x0, y + alto)], fill=fondo)
                d.polygon([(x1 + m, y + m), (x1, y), (x1, y + alto)], fill=fondo)
            d.rounded_rectangle([x0, y, x1, y + alto], radius=alto / 2 if not cinta else 4,
                                fill=fondo, outline=DORADO, width=self.t(3))
            d.text((self.cx, y + alto / 2), texto, font=f, fill=color, anchor="mm")
        return Bloque(alto, dibujar)

    def separacion(self, n: float) -> Bloque:
        return Bloque(self.t(n), lambda d, img, y: None)

    def bloques(self, lineas: list[Linea]) -> list[Bloque]:
        B: list[Bloque] = []
        for ln in lineas:
            e, txt = ln.estilo, ln.texto
            if e == "titulo":
                B.append(self.texto(txt, "titulo", 92))
            elif e == "subtitulo":
                B.append(self.pastilla(f"— {txt} —", 34, CREMA, AZUL, tipo="serif"))
                B.append(self.separacion(10))
            elif e == "especial":
                B += [self.separacion(8), self.texto(txt, "serif_bold", 46)]
            elif e == "especial_desc":
                B.append(self.texto(txt, "cursiva", 25))
            elif e == "especial_precio":
                B += [self.separacion(6), self.pastilla(txt, 40, AZUL, BLANCO)]
            elif e == "menu":
                B += [self.separacion(16), self.pastilla(txt, 64, AZUL, BLANCO, lineas_doradas=True),
                      self.separacion(6)]
            elif e in ("seccion", "seccion_acomp"):
                B += [self.separacion(12), self.pastilla(txt, 34, DORADO_CLARO, AZUL, lineas_doradas=True),
                      self.separacion(4)]
            elif e == "item":
                B.append(self.texto(txt, "serif", 35))
            elif e == "desc":
                B.append(self.texto(txt, "cursiva", 24))
            elif e == "acomp":
                B.append(self.texto(txt, "serif", 29))
            elif e == "pie_rojo":
                B += [self.separacion(18), self.pastilla(txt, 28, ROJO, BLANCO, tipo="sans_bold", cinta=True)]
            elif e == "pie":
                B += [self.separacion(8), self.pastilla(txt, 28, AZUL, BLANCO, tipo="sans_bold")]
            elif e == "pie_whatsapp":
                B += [self.separacion(8), self.pastilla(txt, 34, AZUL, BLANCO, tipo="sans_bold")]
            else:
                B.append(self.texto(txt, "serif", 30))
        return B


# --------------------------------------------------------------------------- #
# Composición
# --------------------------------------------------------------------------- #

PANEL = (0.13, 0.025, 0.87, 0.975)  # x0, y0, x1, y1 relativos


def generar_imagen(menu: dict, ajustes: dict, destino: Path, fondo: Path | None = None) -> Path:
    if fondo is None:
        fondo = elegir_fondo()
    if fondo and fondo.exists():
        with Image.open(fondo) as f:
            base = _cubrir(f.convert("RGB"))
    else:
        base = _fondo_por_defecto()

    x0, y0, x1, y1 = (round(PANEL[0] * W), round(PANEL[1] * H), round(PANEL[2] * W), round(PANEL[3] * H))
    alto_panel = y1 - y0 - 50
    lineas = lineas_menu(menu, ajustes)

    # Escala más grande con la que todo cabe en el pergamino.
    escala = 1.15
    while escala > 0.5:
        bloques = Disenador(x0, x1, escala).bloques(lineas)
        total = sum(b.alto for b in bloques)
        if total <= alto_panel:
            break
        escala -= 0.03

    # Pergamino semitransparente con sombra y borde dorado.
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle([x0 + 8, y0 + 12, x1 + 8, y1 + 12], 42, fill=(0, 0, 0, 110))
    capa = Image.alpha_composite(capa, sombra.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(capa)
    d.rounded_rectangle([x0, y0, x1, y1], 42, fill=(*CREMA, 246), outline=DORADO, width=7)
    d.rounded_rectangle([x0 + 14, y0 + 14, x1 - 14, y1 - 14], 32, outline=(*DORADO, 160), width=2)
    img = Image.alpha_composite(base.convert("RGBA"), capa)

    # Repartir el espacio sobrante entre bloques (sin exagerar) y centrar.
    sobra = alto_panel - total
    hueco = min(sobra / max(1, len(bloques) - 1), 14 * escala) if sobra > 0 else 0
    y = y0 + 25 + (sobra - hueco * (len(bloques) - 1)) / 2
    d = ImageDraw.Draw(img)
    for b in bloques:
        b.dibujar(d, img, round(y))
        y += b.alto + hueco

    destino.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(destino, "JPEG", quality=92)
    return destino
