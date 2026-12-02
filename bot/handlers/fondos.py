"""
Fondos para la imagen del menú (data/fondos/).

Se suben mandándole fotos o archivos de imagen al bot mientras está abierta
la pantalla de fondos. Mejor como archivo: como foto, Telegram la comprime.
"""

import asyncio
import io
import logging
import time

from PIL import Image, UnidentifiedImageError
from telegram import Update

from documentos.imagen import FONDOS_DIR, listar_fondos
from ui import BTN_INICIO, Ctx, btn, en_boton, mostrar, teclado

log = logging.getLogger(__name__)

LADO_MINIMO = 600
MAX_FONDOS = 60

INSTRUCCIONES = (
    "Mándame las imágenes aquí mismo (mejor como 📎 archivo para que no pierdan calidad). "
    "Pueden ser varias a la vez.\n\n"
    "Consejo: imágenes verticales (2:3, por ejemplo 1024×1536) con la decoración en los bordes "
    "(mapache, Monserrate, flores, café…) y el centro despejado o sencillo, porque ahí va el menú."
)


@en_boton("fon")
async def boton_fondos(update: Update, context: Ctx, args: list[str]) -> None:
    accion = args[0] if args else ""
    if accion == "v" and len(args) > 1:
        await ver_fondo(update, args[1])
        return
    if accion == "D" and len(args) > 1:
        ruta = FONDOS_DIR / args[1]
        if ruta.parent == FONDOS_DIR and ruta.exists():
            ruta.unlink()
        await pantalla_fondos(update, context, "🗑 Fondo eliminado.")
        return
    await pantalla_fondos(update, context)


async def pantalla_fondos(update: Update, context: Ctx, aviso: str = "") -> None:
    fondos = listar_fondos()
    # Mientras esta pantalla esté abierta, las fotos que lleguen se guardan como fondos.
    context.user_data["espera"] = {"tipo": "fondo", "volver": "fon"}
    texto = f"🖼 Fondos de la imagen ({len(fondos)})\n\n"
    texto += ("Cada menú usa uno al azar (sin repetir el anterior).\n\n" if fondos
              else "Todavía no hay fondos: la imagen sale con un fondo sencillo.\n\n")
    texto += INSTRUCCIONES
    if aviso:
        texto = f"{aviso}\n\n{texto}"
    filas = [[btn(f"👀 {i}. {f.stem}", f"fon:v:{f.name}")] for i, f in enumerate(fondos, 1)]
    filas.append([BTN_INICIO])
    await mostrar(update, texto, teclado(*filas))


async def ver_fondo(update: Update, nombre: str) -> None:
    ruta = FONDOS_DIR / nombre
    if ruta.parent != FONDOS_DIR or not ruta.exists():
        await mostrar(update, "Ese fondo ya no existe.", teclado([btn("🔙 Fondos", "fon")]))
        return
    with open(ruta, "rb") as f:
        await update.effective_chat.send_photo(f, caption=nombre)
    await mostrar(update, f"Fondo «{nombre}»", teclado(
        [btn("🗑 Eliminar", f"fon:D:{nombre}"), btn("🔙 Fondos", "fon")]), nuevo=True)


def _guardar(datos: bytes) -> str:
    try:
        img = Image.open(io.BytesIO(datos))
        img.load()
    except (UnidentifiedImageError, OSError):
        raise ValueError("Eso no parece una imagen.") from None
    if min(img.size) < LADO_MINIMO:
        raise ValueError(f"La imagen es muy pequeña ({img.width}×{img.height}). "
                         f"Mínimo {LADO_MINIMO} px de lado.")
    FONDOS_DIR.mkdir(parents=True, exist_ok=True)
    nombre = f"fondo-{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 1000:03d}.jpg"
    img.convert("RGB").save(FONDOS_DIR / nombre, "JPEG", quality=93)
    return nombre


async def recibir_imagen(update: Update, context: Ctx) -> None:
    """MessageHandler de fotos y documentos de imagen."""
    espera = context.user_data.get("espera") or {}
    if espera.get("tipo") != "fondo":
        await update.effective_chat.send_message(
            "Si quieres agregar fondos para la imagen del menú, entra primero a 🖼 Fondos.",
            reply_markup=teclado([btn("🖼 Fondos", "fon")], [BTN_INICIO]))
        return
    if len(listar_fondos()) >= MAX_FONDOS:
        await update.effective_chat.send_message(f"Ya hay {MAX_FONDOS} fondos; elimina alguno primero.")
        return
    msg = update.message
    origen = msg.document if msg.document else msg.photo[-1]
    archivo = await origen.get_file()
    datos = bytes(await archivo.download_as_bytearray())
    try:
        nombre = await asyncio.to_thread(_guardar, datos)
    except ValueError as e:
        await update.effective_chat.send_message(f"⚠️ {e}")
        return
    aviso = "✅ Fondo guardado."
    if not msg.document:
        aviso += " (Llegó como foto comprimida; como archivo queda con mejor calidad.)"
    log.info("Fondo nuevo: %s", nombre)
    await pantalla_fondos(update, context, aviso)
