#!/usr/bin/env bash
# Instala las fuentes del menú para que el PDF (hecho con LibreOffice) se vea
# igual que en Word: Castellar, Bradley Hand ITC y Calibri.
#
# Opción 1 (idéntico): copia los .ttf originales de un PC con Windows/Office
#   (C:\Windows\Fonts\CASTELAR.TTF, BRADHITC.TTF, calibri.ttf, calibrib.ttf)
#   a la carpeta fuentes/ del proyecto y corre este script.
# Opción 2 (parecido): si no están, se instalan alternativas libres:
#   Calibri -> Carlito, Castellar -> Cinzel, Bradley Hand -> Caveat.
set -euo pipefail

RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
DESTINO="$HOME/.local/share/fonts/bot-menu"
mkdir -p "$DESTINO"

if compgen -G "$RAIZ/fuentes/*.[tT][tT][fF]" > /dev/null; then
  cp "$RAIZ"/fuentes/*.[tT][tT][fF] "$DESTINO/"
  echo "Fuentes originales copiadas desde fuentes/."
fi

# Calibri -> Carlito (mismas medidas; LibreOffice la usa sola)
if ! fc-list | grep -qi "calibri\|carlito"; then
  sudo apt-get install -y fonts-crosextra-carlito
fi

descargar() {  # nombre archivo url
  if ! fc-list | grep -qi "$1"; then
    curl -fsSL -o "$DESTINO/$2" "$3" && echo "Instalada $1." || echo "No se pudo descargar $1."
  fi
}
if ! fc-list | grep -qi castellar; then
  descargar Cinzel Cinzel.ttf "https://github.com/google/fonts/raw/main/ofl/cinzel/Cinzel%5Bwght%5D.ttf"
fi
if ! fc-list | grep -qi "bradley hand"; then
  descargar Caveat Caveat.ttf "https://github.com/google/fonts/raw/main/ofl/caveat/Caveat%5Bwght%5D.ttf"
fi

# Que "Castellar" y "Bradley Hand ITC" usen las alternativas si no están las originales.
mkdir -p "$HOME/.config/fontconfig/conf.d"
cat > "$HOME/.config/fontconfig/conf.d/60-bot-menu.conf" <<CONF
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <alias binding="same"><family>Castellar</family><prefer><family>Cinzel</family></prefer></alias>
  <alias binding="same"><family>Bradley Hand ITC</family><prefer><family>Caveat</family></prefer></alias>
  <alias binding="same"><family>Calibri</family><prefer><family>Carlito</family></prefer></alias>
</fontconfig>
CONF

fc-cache -f "$DESTINO" > /dev/null
echo "Listo. Fuentes disponibles:"
fc-list : family | grep -iE "castellar|cinzel|bradley|caveat|calibri|carlito" | sort -u
