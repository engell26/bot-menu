"""Configuración global: variables de entorno, rutas y zona horaria."""

import os
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

DATA_DIR = Path(os.getenv("DATA_DIR", RAIZ / "data"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", RAIZ / "output"))
# Logo: si existe data/logo.png se usa ese; si no, el que viene con el bot.
_LOGO_PROPIO = DATA_DIR / "logo.png"
LOGO_PATH = _LOGO_PROPIO if _LOGO_PROPIO.exists() else RAIZ / "bot" / "documentos" / "recursos" / "logo.png"

TOKEN = os.getenv("TOKEN", "")
ZONA_HORARIA = ZoneInfo(os.getenv("TIMEZONE", "America/Bogota"))


def _parse_ids(valor: str) -> set[int]:
    ids = set()
    for parte in valor.replace(";", ",").split(","):
        parte = parte.strip()
        if parte.lstrip("-").isdigit():
            ids.add(int(parte))
    return ids


# IDs de Telegram autorizados (RN05). Si está vacío nadie puede usar el bot.
USUARIOS_AUTORIZADOS = _parse_ids(os.getenv("AUTHORIZED_IDS", ""))


def hoy() -> date:
    """Fecha actual en la zona horaria del restaurante."""
    return datetime.now(ZONA_HORARIA).date()
