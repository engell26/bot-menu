#!/usr/bin/env bash
# Instala el bot como servicio de usuario de systemd: arranca solo al prender
# el PC (aunque no se inicie sesión) y se reinicia si se cae.
#
#   ./deploy/instalar_servicio.sh
#
# Comandos útiles después:
#   systemctl --user status bot-menu      # ver si está corriendo
#   systemctl --user restart bot-menu     # reiniciar (p. ej. después de actualizar)
#   journalctl --user -u bot-menu -f      # ver los logs en vivo
set -euo pipefail

RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="$RAIZ/venv/bin/python"

if [ ! -x "$PYTHON" ]; then
  echo "No encontré $PYTHON. Primero: python3 -m venv venv && venv/bin/pip install -r requirements.txt"
  exit 1
fi
if [ ! -f "$RAIZ/.env" ]; then
  echo "Falta $RAIZ/.env (copia .env.example y pon TOKEN y AUTHORIZED_IDS)."
  exit 1
fi
command -v soffice >/dev/null || echo "Aviso: LibreOffice no está instalado (sudo apt install libreoffice-writer). El PDF se generará sin él."

mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/bot-menu.service" <<UNIT
[Unit]
Description=Bot Menú Glotón D.C.
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=$RAIZ/bot
ExecStart=$PYTHON main.py
Restart=always
RestartSec=10

[Install]
WantedBy=default.target
UNIT

systemctl --user daemon-reload
systemctl --user enable --now bot-menu
# Permite que el servicio corra sin tener la sesión abierta.
loginctl enable-linger "$USER" || echo "No se pudo activar linger; el bot arrancará al iniciar sesión."
systemctl --user --no-pager status bot-menu | head -5
