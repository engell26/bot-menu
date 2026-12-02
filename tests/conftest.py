"""
Configuración de pruebas: datos y salidas en carpetas temporales, y objetos
falsos de Telegram para recorrer los flujos del bot sin conectarse.
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

_TMP = Path(tempfile.mkdtemp(prefix="botmenu-tests-"))
os.environ["DATA_DIR"] = str(_TMP / "data")
os.environ["OUTPUT_DIR"] = str(_TMP / "output")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bot"))

import pytest  # noqa: E402


class FakeChat:
    def __init__(self):
        self.mensajes: list[tuple[str, object]] = []
        self.documentos: list[str] = []

    async def send_message(self, texto, reply_markup=None):
        self.mensajes.append((texto, reply_markup))

    async def send_document(self, f, filename=None):
        self.documentos.append(filename)

    async def send_photo(self, f, caption=None):
        self.documentos.append(Path(f.name).name)


class FakeQuery:
    def __init__(self, chat, data):
        self.chat, self.data = chat, data

    async def answer(self, *a, **k):
        pass

    async def edit_message_text(self, texto, reply_markup=None):
        self.chat.mensajes.append((texto, reply_markup))


class Sesion:
    """Simula a un usuario tocando botones y escribiendo."""

    def __init__(self):
        self.chat = FakeChat()
        self.context = SimpleNamespace(user_data={})

    def _update(self, query=None, texto=None):
        return SimpleNamespace(
            callback_query=query,
            effective_chat=self.chat,
            effective_user=SimpleNamespace(id=1, full_name="Test"),
            message=SimpleNamespace(text=texto) if texto is not None else None,
        )

    def tocar(self, data: str):
        from handlers.inicio import enrutar_boton
        asyncio.run(enrutar_boton(self._update(query=FakeQuery(self.chat, data)), self.context))
        return self

    def escribir(self, texto: str):
        from handlers.inicio import enrutar_texto
        asyncio.run(enrutar_texto(self._update(texto=texto), self.context))
        return self

    def enviar_imagen(self, datos: bytes, como_archivo: bool = True):
        """Simula mandarle una imagen al bot (como archivo o como foto)."""
        from handlers.fondos import recibir_imagen

        class Archivo:
            async def download_as_bytearray(self_):
                return bytearray(datos)

        class Adjunto:
            async def get_file(self_):
                return Archivo()

        msg = SimpleNamespace(document=Adjunto() if como_archivo else None,
                              photo=[Adjunto()], text=None)
        upd = self._update()
        upd.message = msg
        asyncio.run(recibir_imagen(upd, self.context))
        return self

    @property
    def ultimo(self) -> str:
        return self.chat.mensajes[-1][0]

    @property
    def botones(self) -> dict[str, str]:
        """{texto del botón: callback_data} del último mensaje."""
        kb = self.chat.mensajes[-1][1]
        if kb is None:
            return {}
        return {b.text: b.callback_data for fila in kb.inline_keyboard for b in fila}

    def boton(self, contiene: str) -> str:
        for texto, data in self.botones.items():
            if contiene in texto:
                return data
        raise AssertionError(f"No hay botón con «{contiene}». Hay: {list(self.botones)}")


@pytest.fixture(autouse=True)
def datos_limpios():
    import shutil
    for d in ("data", "output"):
        shutil.rmtree(_TMP / d, ignore_errors=True)
    (_TMP / "data").mkdir()
    yield


@pytest.fixture
def sesion():
    import handlers.ajustes  # noqa: F401  registra botones
    import handlers.catalogo  # noqa: F401
    import handlers.fondos  # noqa: F401
    import handlers.menu_dia  # noqa: F401
    return Sesion()
