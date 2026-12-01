"""
Helpers de interfaz compartidos por todos los handlers.

Entrada de texto: en vez de ConversationHandler se guarda en
context.user_data["espera"] qué dato está esperando el bot. Un único
MessageHandler (handlers/inicio.py) lo despacha a la función registrada
con @al_recibir_texto("tipo").
"""

import logging
from typing import Awaitable, Callable

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

log = logging.getLogger(__name__)

Ctx = ContextTypes.DEFAULT_TYPE
ManejadorTexto = Callable[[Update, Ctx, str, dict], Awaitable[None]]
ManejadorBoton = Callable[[Update, Ctx, list[str]], Awaitable[None]]

MANEJADORES_TEXTO: dict[str, ManejadorTexto] = {}
MANEJADORES_BOTON: dict[str, ManejadorBoton] = {}
MAX_BOTON = 60


def en_boton(prefijo: str):
    """
    Registra el manejador de los botones cuyo callback_data empieza por
    'prefijo'. Formato: 'prefijo:arg1:arg2' -> fn(update, context, [arg1, arg2]).
    """
    def registrar(fn: ManejadorBoton) -> ManejadorBoton:
        MANEJADORES_BOTON[prefijo] = fn
        return fn
    return registrar


async def ir_a(update: Update, context: "Ctx", data: str) -> None:
    """Ejecuta la pantalla asociada a un callback_data."""
    prefijo, *args = data.split(":")
    fn = MANEJADORES_BOTON.get(prefijo)
    if fn is None:
        log.warning("Botón sin manejador: %s", data)
        fn, args = MANEJADORES_BOTON["inicio"], []
    await fn(update, context, args)


def al_recibir_texto(tipo: str):
    def registrar(fn: ManejadorTexto) -> ManejadorTexto:
        MANEJADORES_TEXTO[tipo] = fn
        return fn
    return registrar


def btn(texto: str, data: str) -> InlineKeyboardButton:
    if len(texto) > MAX_BOTON:
        texto = texto[: MAX_BOTON - 1] + "…"
    return InlineKeyboardButton(texto, callback_data=data)


def teclado(*filas) -> InlineKeyboardMarkup:
    """teclado([btn, btn], [btn]) — ignora filas vacías."""
    return InlineKeyboardMarkup([list(f) for f in filas if f])


BTN_INICIO = btn("🏠 Inicio", "inicio")


async def mostrar(update: Update, texto: str, kb: InlineKeyboardMarkup | None = None,
                  nuevo: bool = False) -> None:
    """
    Si viene de un botón, edita ese mensaje; si viene de texto (o nuevo=True),
    envía uno nuevo. Así el chat no se llena de mensajes.
    """
    q = update.callback_query
    if q and not nuevo:
        try:
            await q.edit_message_text(texto, reply_markup=kb)
            return
        except BadRequest as e:
            if "not modified" in str(e).lower():
                return
            log.debug("No se pudo editar, se envía nuevo: %s", e)
    await update.effective_chat.send_message(texto, reply_markup=kb)


async def pedir_texto(update: Update, context: Ctx, tipo: str, mensaje: str,
                      datos: dict | None = None, extra: list | None = None,
                      volver: str = "inicio") -> None:
    """Muestra una pregunta y deja al bot esperando la respuesta escrita."""
    context.user_data["espera"] = {"tipo": tipo, "volver": volver, **(datos or {})}
    filas = [extra] if extra else []
    filas.append([btn("❌ Cancelar", "txt:cancelar")])
    await mostrar(update, mensaje, teclado(*filas))


def dejar_de_esperar(context: Ctx) -> dict | None:
    return context.user_data.pop("espera", None)
