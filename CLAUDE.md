# CLAUDE.md

Guía para Claude Code (claude.ai/code) al trabajar en este repositorio.

## Proyecto

Bot Menú Glotón D.C.: bot de Telegram (python-telegram-bot 22) para armar el menú diario de un restaurante y generar PDF y Word. Los datos se guardan en archivos JSON dentro de `data/`. Todo el código y los textos están en español.

## Comandos

```bash
pip install -r requirements.txt
cd bot && python main.py     # ejecutar (necesita .env con TOKEN y AUTHORIZED_IDS)
pytest                       # pruebas (desde la raíz)
```

## Arquitectura

- **No se usa ConversationHandler.** Hay un solo `CallbackQueryHandler` y un solo `MessageHandler` (en `handlers/inicio.py`).
  - **Botones:** `callback_data` tiene la forma `prefijo:arg1:arg2`. Cada prefijo se registra con `@en_boton("prefijo")` en `ui.py`. Prefijos: `inicio`, `w` (asistente), `cat`, `aj`, `his`, `fon` (fondos), `txt`.
  - **Texto:** `pedir_texto()` guarda `user_data["espera"] = {"tipo": ...}` y el texto se despacha a `@al_recibir_texto("tipo")`. Si el manejador lanza `ErrorDatos`, se muestra el mensaje y el bot sigue esperando.
- El menú en proceso vive en `user_data["wiz"]` y se guarda con `PicklePersistence` (`data/estado_bot.pickle`).
- **Modelo del menú** (`menu.py`): `secciones` (una por precio del día, cada una con sus platos), `especiales` (cada uno con su precio, salen arriba como "HOY …"), `entradas`, `principios` y `acompanamientos`. Los menús guardan nombres, no IDs.
- **Catálogo** (`storage.Catalogo`): los IDs son estables y no se reindexan al borrar. Los nombres se comparan con `normalizar()` (sin tildes ni mayúsculas).
- **Documentos:** el texto y su orden salen de `documentos/contenido.py` (`lineas_menu`). Los usan `word.py`, `pdf.py` e `imagen.py` (fondo de `data/fondos/` + pergamino con el texto dibujado con Pillow; la IA nunca escribe texto), así que los cambios de contenido se hacen ahí. El PDF sale de convertir el .docx con LibreOffice cuando está disponible; si no, se dibuja con fpdf2.
- **Fotos:** un `MessageHandler` de imágenes (`handlers/fondos.py`) las guarda como fondos solo si `espera.tipo == "fondo"`.
- **Pruebas:** `tests/conftest.py` trae `Sesion`, que simula tocar botones (`tocar`) y escribir (`escribir`).

## Reglas de negocio

- RN01: un menú por fecha (corregir reemplaza `data/menus/AAAA-MM-DD.json`).
- RN02: no hay nombres duplicados en el catálogo.
- RN03: los especiales tienen `dias` (0=lunes) y se sugieren esos días.
- RN05: acceso restringido a `AUTHORIZED_IDS`.
