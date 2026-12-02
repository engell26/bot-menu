"""Inicio, permisos, comandos y enrutadores de botones y texto."""

import logging

from telegram import Update
from telegram.ext import ApplicationHandlerStop

from config import USUARIOS_AUTORIZADOS
from storage import ErrorDatos
from ui import (BTN_INICIO, MANEJADORES_TEXTO, Ctx, btn, dejar_de_esperar,
                en_boton, ir_a, mostrar, teclado)

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Permisos (RN05)
# --------------------------------------------------------------------------- #

async def verificar_acceso(update: Update, context: Ctx) -> None:
    """Corre antes que cualquier otro handler; corta si el usuario no está autorizado."""
    usuario = update.effective_user
    if usuario and usuario.id in USUARIOS_AUTORIZADOS:
        return
    if usuario:
        log.warning("Acceso denegado a %s (%s)", usuario.id, usuario.full_name)
        texto = (f"⛔ No tienes acceso a este bot.\n\nTu ID de Telegram es: {usuario.id}\n"
                 "Pídele al administrador que lo agregue a AUTHORIZED_IDS en el archivo .env.")
        if update.callback_query:
            await update.callback_query.answer("No autorizado", show_alert=True)
        elif update.effective_chat:
            await update.effective_chat.send_message(texto)
    raise ApplicationHandlerStop


# --------------------------------------------------------------------------- #
# Pantalla principal y comandos
# --------------------------------------------------------------------------- #

TEXTO_INICIO = "🍽 Bot Menú Glotón D.C.\n\n¿Qué quieres hacer?"


def teclado_inicio():
    return teclado(
        [btn("📝 Armar menú", "w")],
        [btn("📚 Catálogo", "cat"), btn("🗂 Historial", "his")],
        [btn("🖼 Fondos de la imagen", "fon"), btn("⚙️ Datos", "aj")],
    )


@en_boton("inicio")
async def pantalla_inicio(update: Update, context: Ctx, args: list[str]) -> None:
    dejar_de_esperar(context)
    await mostrar(update, TEXTO_INICIO, teclado_inicio())


async def cmd_start(update: Update, context: Ctx) -> None:
    dejar_de_esperar(context)
    await mostrar(update, TEXTO_INICIO, teclado_inicio(), nuevo=True)


async def cmd_menu(update: Update, context: Ctx) -> None:
    dejar_de_esperar(context)
    await ir_a(update, context, "w")


async def cmd_cancelar(update: Update, context: Ctx) -> None:
    dejar_de_esperar(context)
    context.user_data.pop("wiz", None)
    await mostrar(update, "❌ Cancelado.\n\n" + TEXTO_INICIO, teclado_inicio(), nuevo=True)


async def cmd_ayuda(update: Update, context: Ctx) -> None:
    await update.effective_chat.send_message(
        "Comandos:\n"
        "/start — menú principal\n"
        "/menu — armar el menú del día\n"
        "/cancelar — cancela lo que estés haciendo\n"
        "/id — muestra tu ID de Telegram",
        reply_markup=teclado([BTN_INICIO]),
    )


async def cmd_id(update: Update, context: Ctx) -> None:
    await update.effective_chat.send_message(f"Tu ID de Telegram es: {update.effective_user.id}")


# --------------------------------------------------------------------------- #
# Enrutadores
# --------------------------------------------------------------------------- #

async def enrutar_boton(update: Update, context: Ctx) -> None:
    q = update.callback_query
    await q.answer()
    data = q.data or "inicio"
    # Tocar cualquier botón que no sea parte de la pregunta anula la espera de texto.
    if not data.startswith("txt:"):
        dejar_de_esperar(context)
    await ir_a(update, context, data)


@en_boton("txt")
async def botones_texto(update: Update, context: Ctx, args: list[str]) -> None:
    """txt:cancelar vuelve a la pantalla anterior; txt:omitir responde vacío."""
    espera = context.user_data.get("espera")
    if not espera:
        await ir_a(update, context, "inicio")
        return
    if args and args[0] == "omitir":
        await procesar_texto(update, context, "")
        return
    dejar_de_esperar(context)
    await ir_a(update, context, espera.get("volver", "inicio"))


async def enrutar_texto(update: Update, context: Ctx) -> None:
    await procesar_texto(update, context, update.message.text or "")


async def procesar_texto(update: Update, context: Ctx, texto: str) -> None:
    espera = context.user_data.get("espera")
    if not espera:
        await mostrar(update, "Usa los botones 👇\n\n" + TEXTO_INICIO, teclado_inicio(), nuevo=True)
        return
    fn = MANEJADORES_TEXTO.get(espera["tipo"])
    if fn is None:
        dejar_de_esperar(context)
        await ir_a(update, context, "inicio")
        return
    try:
        await fn(update, context, texto.strip(), espera)
    except ErrorDatos as e:
        # El dato no es válido: se sigue esperando la respuesta.
        await update.effective_chat.send_message(
            f"⚠️ {e}\n\nIntenta de nuevo o toca ❌ Cancelar.",
            reply_markup=teclado([btn("❌ Cancelar", "txt:cancelar")]),
        )


async def manejar_error(update: object, context: Ctx) -> None:
    log.exception("Error no controlado", exc_info=context.error)
    if isinstance(update, Update) and update.effective_chat:
        try:
            await update.effective_chat.send_message(
                "😕 Algo salió mal. Intenta de nuevo.", reply_markup=teclado([BTN_INICIO]))
        except Exception:  # noqa: BLE001 - no fallar dentro del manejador de errores
            pass
