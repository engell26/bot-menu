# Bot Menú Glotón D.C.

Bot de Telegram para armar el menú del día del restaurante Glotón D.C. y
entregarlo en **PDF** y **Word (.docx)**, listo para compartir o editar a mano.

## Cómo se usa

`/start` abre el menú principal:

| Botón | Qué hace |
|-------|----------|
| 📝 Armar menú | Asistente paso a paso (ver abajo) |
| 📚 Catálogo | Agregar, editar o eliminar almuerzos, especiales, entradas y acompañamientos |
| 🗂 Historial | Ver, reenviar o corregir menús anteriores |
| ⚙️ Datos del restaurante | Nombre, pagos, dirección, WhatsApp y costo del desechable |

Comandos: `/start`, `/menu`, `/cancelar`, `/ayuda`, `/id`.

### Armar el menú

1. **Día:** hoy o mañana.
2. **Precios del día:** propone los del último menú (por ejemplo $13.000 · $15.000 · $17.000) o se escriben otros (`13 15 17 21`). Pueden ser 3, 4 o los que se necesiten.
3. **Almuerzos de cada precio:** se tocan para marcarlos. También se puede crear un almuerzo nuevo en ese momento.
4. **Especiales:** cada uno lleva su propio precio. Los especiales del fin de semana se sugieren según el día.
5. **Entradas y acompañamientos:** vienen marcados los del último menú.
6. **Resumen:** se puede corregir cualquier parte. Al final se genera y se envía el PDF y el Word.

Solo hay **un menú por día**. Si ya existe, el bot ofrece reenviarlo o corregirlo, y el corregido reemplaza al anterior.

## Instalación

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # y poner TOKEN y AUTHORIZED_IDS
cd bot && python main.py
```

Si **LibreOffice** está instalado, el PDF se genera a partir del mismo Word, así que los dos quedan idénticos. Si no, el PDF se dibuja directamente con fpdf2.

El logo es opcional: basta con poner un archivo `data/logo.png`.

## Pruebas

```bash
pytest
```

Las pruebas recorren los flujos completos con botones simulados, sin conectarse a Telegram.

## Estructura

```
bot/
  main.py            # arranque, registro de handlers, persistencia
  config.py          # .env, rutas, zona horaria
  storage.py         # catálogos JSON, ajustes e historial
  menu.py            # modelo del menú, precios y resumen
  ui.py              # teclados, enrutador de botones y de texto
  handlers/
    inicio.py        # /start, permisos, enrutadores
    menu_dia.py      # asistente para armar el menú
    catalogo.py      # CRUD del catálogo
    ajustes.py       # datos del restaurante e historial
  documentos/
    word.py          # generación .docx
    pdf.py           # generación .pdf
data/                # catálogos (.json), ajustes, menus/ (historial)
output/              # archivos generados por fecha (no se sube a git)
tests/
```

## Reglas de negocio

| ID | Regla |
|----|-------|
| RN01 | Un menú por día (corregirlo lo reemplaza) |
| RN02 | No hay nombres duplicados en el catálogo (sin importar tildes ni mayúsculas) |
| RN03 | Los especiales se sugieren automáticamente según el día de la semana |
| RN04 | Todo se puede corregir en el resumen antes de generar |
| RN05 | Solo los IDs que estén en `AUTHORIZED_IDS` pueden usar el bot |
| RN06 | Se entrega en .docx (editable) y en .pdf |
