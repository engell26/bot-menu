"""
Bot Menú Glotón D.C. — punto de entrada.

    cd bot && python main.py
"""

import logging
import sys

from telegram import BotCommand, Update
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, MessageHandler,
                          PersistenceInput, PicklePersistence, TypeHandler, filters)

from config import DATA_DIR, RAIZ, TOKEN, USUARIOS_AUTORIZADOS
# Importar los módulos registra sus botones y entradas de texto.
from handlers import ajustes, catalogo, menu_dia  # noqa: F401
from handlers.fondos import recibir_imagen
from handlers.inicio import (cmd_ayuda, cmd_cancelar, cmd_id, cmd_menu, cmd_start, enrutar_boton,
                             enrutar_texto, manejar_error, verificar_acceso)

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
    handlers=[logging.StreamHandler(), logging.FileHandler(RAIZ / "bot.log", encoding="utf-8")],
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("bot")


async def al_iniciar(app: Application) -> None:
    await app.bot.set_my_commands([
        BotCommand("start", "Menú principal"),
        BotCommand("menu", "Armar el menú del día"),
        BotCommand("cancelar", "Cancelar lo que estés haciendo"),
        BotCommand("ayuda", "Ayuda"),
    ])


def construir_app(token: str) -> Application:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    persistencia = PicklePersistence(filepath=DATA_DIR / "estado_bot.pickle",
                                     store_data=PersistenceInput(bot_data=False, chat_data=False,
                                                                 user_data=True, callback_data=False))
    app = Application.builder().token(token).persistence(persistencia).post_init(al_iniciar).build()

    # Corre antes que todo: a quien no esté autorizado le responde con su ID y corta.
    app.add_handler(TypeHandler(Update, verificar_acceso), group=-1)

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("menu", cmd_menu))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CommandHandler(["cancelar", "cancel"], cmd_cancelar))
    app.add_handler(CommandHandler(["ayuda", "help"], cmd_ayuda))
    app.add_handler(CallbackQueryHandler(enrutar_boton))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, enrutar_texto))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, recibir_imagen))
    app.add_error_handler(manejar_error)
    return app


def main() -> None:
    if not TOKEN:
        sys.exit("Falta TOKEN en el archivo .env")
    if not USUARIOS_AUTORIZADOS:
        log.warning("AUTHORIZED_IDS está vacío: nadie podrá usar el bot. "
                    "Escríbele /id al bot y agrega ese número al .env.")
    construir_app(TOKEN).run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
