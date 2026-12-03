# Bot Menú Glotón D.C.

Bot de Telegram para armar el menú del día del restaurante Glotón D.C. y
entregarlo en **PDF** y **Word (.docx)**, listo para compartir o editar a mano.

## Cómo se usa

`/start` abre el menú principal:

| Botón | Qué hace |
|-------|----------|
| 📝 Armar menú | Asistente paso a paso (ver abajo) |
| 📚 Catálogo | Agregar, editar o eliminar almuerzos, especiales, entradas, principios y acompañamientos |
| 🗂 Historial | Ver, reenviar o corregir menús anteriores |
| 🖼 Fondos de la imagen | Subir o borrar los fondos para la imagen del menú |
| ⚙️ Datos | Nombre, pagos, dirección, WhatsApp y costo del desechable |

Comandos: `/start`, `/menu`, `/cancelar`, `/ayuda`, `/id`.

### Armar el menú

1. **Día:** hoy o mañana.
2. **Precios del día:** propone los del último menú (por ejemplo $13.000 · $15.000 · $17.000) o se escriben otros (`13 15 17 21`). Pueden ser 3, 4 o los que se necesiten.
3. **Almuerzos de cada precio:** se tocan para marcarlos. También se puede crear un almuerzo nuevo en ese momento.
4. **Especiales ("HOY …"):** cada uno lleva su propio precio y salen arriba del menú. Los del fin de semana se sugieren según el día.
5. **Entradas y principios:** se eligen cada día (los principios son opcionales).
6. **Acompañamientos:** vienen marcados los del último menú.
7. **Resumen:** se puede corregir cualquier parte. Al final el bot manda la **imagen**, el **PDF** y el **Word**. Si la imagen no gusta, el botón 🔄 la rehace con otro fondo.

### Imagen del menú

El bot toma uno de los fondos de `data/fondos/` al azar, sin repetir el anterior, y le pone encima un pergamino con el menú. La IA solo se usa para hacer los fondos; **el texto lo escribe el bot**, así que precios, Nequi y dirección nunca salen con errores.

Los fondos se suben desde Telegram: en 🖼 Fondos de la imagen se le mandan las imágenes al bot, mejor como archivo. Conviene que sean verticales (2:3, por ejemplo 1024×1536), con la decoración en los bordes y el centro despejado.

Solo hay **un menú por día**. Si ya existe, el bot ofrece reenviarlo o corregirlo, y el corregido reemplaza al anterior.

## Instalación

Guía completa paso a paso para el PC del restaurante: [INSTALACION.md](INSTALACION.md).

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # y poner TOKEN y AUTHORIZED_IDS
cd bot && python main.py
```

### Dejarlo corriendo en el PC (Linux)

```bash
sudo apt install libreoffice-writer    # para que el PDF salga igual al Word
./deploy/instalar_fuentes.sh           # Castellar / Bradley Hand / Calibri (o alternativas libres)
./deploy/instalar_servicio.sh          # arranca solo al prender el PC y se reinicia si se cae
journalctl --user -u bot-menu -f       # ver logs
```

Si **LibreOffice** está instalado, el PDF se genera a partir del mismo Word, así que los dos quedan idénticos. Si no, el PDF se dibuja directamente con fpdf2.

El Word replica los modelos del restaurante: hoja carta con el mismo menú dos veces, lado a lado, para imprimir y cortar. Las letras se agrandan o se achican solas según cuánto texto haya. El logo viene incluido; para cambiarlo, pon otro en `data/logo.png`.

Para que el PDF use exactamente las fuentes del Word, copia `CASTELAR.TTF`, `BRADHITC.TTF`, `calibri.ttf` y `calibrib.ttf` desde un PC con Windows (`C:\Windows\Fonts`) a la carpeta `fuentes/` y corre `./deploy/instalar_fuentes.sh`.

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
