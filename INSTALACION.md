# Instalación en el PC (Linux) — paso a paso

Instrucciones para dejar el bot corriendo en el PC del restaurante.
Están escritas para que las siga una persona o un agente. Los pasos marcados con
**[DUEÑO]** necesitan algo que solo tiene el dueño: su Telegram, una contraseña o una decisión.

Supuestos: Ubuntu, Debian o derivados (comandos `apt`). Para Fedora o Arch, ver el final.

---

## 0. Datos que hay que tener a mano

| Dato | Quién lo da |
|------|-------------|
| Carpeta donde va el proyecto (ej. `~/Documentos/bot-menu`) | **[DUEÑO]** |
| Contraseña de `sudo` del PC | **[DUEÑO]** |
| Acceso a GitHub al repo privado `engell26/bot-menu` | **[DUEÑO]** (ver paso 2) |
| Token del bot de Telegram | **[DUEÑO]** (ver paso 4) |

En todos los comandos, reemplazar `CARPETA` por la ruta elegida, por ejemplo:

```bash
CARPETA="$HOME/Documentos/bot-menu"
```

---

## 1. Paquetes del sistema

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip libreoffice-writer fonts-crosextra-carlito curl fontconfig
python3 --version   # debe ser 3.10 o más nuevo
```

---

## 2. Bajar el proyecto

El repositorio es privado, así que hay que entrar con la cuenta de GitHub del dueño. Lo más fácil es con `gh`:

```bash
sudo apt install -y gh
gh auth login          # [DUEÑO] GitHub.com → HTTPS → navegador o token
```

Después se clona la rama que tiene el bot nuevo:

```bash
mkdir -p "$(dirname "$CARPETA")"
gh repo clone engell26/bot-menu "$CARPETA" -- -b ccr-02bd0832-qb15cy
cd "$CARPETA"
git log --oneline -1   # debe mostrar un commit reciente, p. ej. "Imagen del menú: ..."
```

> Si el código ya se pasó a `main`, se quita `-- -b ccr-02bd0832-qb15cy`.

---

## 3. Entorno de Python y pruebas

```bash
cd "$CARPETA"
python3 -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt
venv/bin/pytest -q          # debe decir: 22 passed (o más)
```

Si alguna prueba falla, **no seguir**: hay que guardar la salida completa y mandársela al dueño.

---

## 4. Crear el bot en Telegram — [DUEÑO]

Esto se hace desde el celular del dueño:

1. En Telegram, abrir **@BotFather** y mandar `/newbot`.
2. Ponerle un nombre, por ejemplo `Menú Glotón D.C.`, y un usuario que termine en `bot`, por ejemplo `gloton_menu_bot`.
3. BotFather responde con un **token** con esta forma: `123456789:AAH...`. Hay que pasárselo al agente por un canal privado, nunca en un grupo.

---

## 5. Archivo `.env`

```bash
cd "$CARPETA"
cp .env.example .env
chmod 600 .env
```

Editar `.env` para que quede así, con el token real:

```
TOKEN=123456789:AAH-el-token-real
AUTHORIZED_IDS=
```

`AUTHORIZED_IDS` se deja vacío por ahora y se llena en el paso 8.

---

## 6. Fuentes del menú

```bash
cd "$CARPETA"
./deploy/instalar_fuentes.sh
```

Al final el script muestra las fuentes disponibles. Debe aparecer al menos **Carlito**, y ojalá también **Cinzel** y **Caveat**. Si no se pudieron descargar, el bot funciona igual, solo que con otras letras.

Opcional, para que quede idéntico al Word:
1. **[DUEÑO]** Conseguir de un PC con Windows estos archivos de `C:\Windows\Fonts`: `CASTELAR.TTF`, `BRADHITC.TTF`, `calibri.ttf` y `calibrib.ttf`.
2. Copiarlos a `CARPETA/fuentes/`.
3. Volver a correr `./deploy/instalar_fuentes.sh`.

---

## 7. Dejarlo corriendo como servicio

```bash
cd "$CARPETA"
./deploy/instalar_servicio.sh
```

Esto hace dos cosas:
- **Arranque automático:** el bot arranca solo al prender el PC (aunque nadie inicie sesión) y se reinicia si se cae.
- **Verificación:** al final muestra el estado, que debe decir `active (running)`.

Para revisar que arrancó bien:

```bash
systemctl --user status bot-menu --no-pager
journalctl --user -u bot-menu -n 30 --no-pager
```

En los logs es normal ver el aviso de que `AUTHORIZED_IDS` está vacío. Si aparece `Falta TOKEN` o `InvalidToken`, el token del `.env` está mal.

---

## 8. Autorizar a los usuarios — [DUEÑO]

1. Cada persona que va a usar el bot lo busca en Telegram por su usuario (`@gloton_menu_bot`) y le manda `/start`.
2. Como todavía no está autorizada, el bot le responde: **"Tu ID de Telegram es: 123456789"**.
3. Esos números se agregan al `.env`, separados por coma:
   ```
   AUTHORIZED_IDS=123456789,987654321
   ```
4. Se reinicia el bot:
   ```bash
   systemctl --user restart bot-menu
   ```
5. Se manda `/start` de nuevo y ahora debe aparecer el menú principal con botones.

---

## 9. Primera configuración desde Telegram — [DUEÑO]

1. **⚙️ Datos:** revisar Nequi, dirección, WhatsApp y el costo del desechable.
2. **📚 Catálogo:** revisar los almuerzos, especiales, entradas, principios y acompañamientos. Viene cargado con los platos de los menús de noviembre; se agrega o se borra lo que haga falta.
3. **🖼 Fondos de la imagen:** mandar los 10–20 fondos, **como archivo** (📎), no como foto.
4. **📝 Armar menú:** hacer un menú de prueba para el día y revisar la imagen, el PDF y el Word que llegan.

---

## 10. Logo en buena calidad (opcional)

Si existe el logo original del mapache, se guarda como `CARPETA/data/logo.png` y se reinicia el bot. Sin ese archivo se usa el que viene incluido, que es de baja resolución.

---

## Mantenimiento

| Para | Comando |
|------|---------|
| Ver si está corriendo | `systemctl --user status bot-menu --no-pager` |
| Ver logs en vivo | `journalctl --user -u bot-menu -f` |
| Reiniciar | `systemctl --user restart bot-menu` |
| Detener | `systemctl --user stop bot-menu` |
| Actualizar el código | `cd "$CARPETA" && git pull && venv/bin/pip install -r requirements.txt && systemctl --user restart bot-menu` |

Datos importantes que conviene respaldar: la carpeta `CARPETA/data/` (catálogo, historial de menús y fondos) y el archivo `CARPETA/.env`.

---

## Si algo falla

| Síntoma | Causa probable |
|---------|----------------|
| El bot no responde nada | El servicio no está corriendo (`status`) o el token está mal (ver logs) |
| Responde "No tienes acceso" | Falta ese ID en `AUTHORIZED_IDS`, o no se reinició después de editar `.env` |
| El PDF sale con letras raras | Faltan fuentes: correr `./deploy/instalar_fuentes.sh` y reiniciar |
| El PDF se ve distinto al Word | LibreOffice no está instalado (`sudo apt install libreoffice-writer`) y el bot está usando su PDF de respaldo |
| El bot no arranca al prender el PC | Correr `loginctl enable-linger $USER` y reiniciar el PC |

## Otras distribuciones

- **Fedora:** `sudo dnf install git python3 libreoffice-writer google-carlito-fonts curl fontconfig gh`
- **Arch:** `sudo pacman -S git python libreoffice-fresh ttf-carlito curl fontconfig github-cli`

En Fedora y Arch, `instalar_fuentes.sh` intenta usar `apt` para Carlito; como ya se instaló con el comando de arriba, ese paso se salta solo.
