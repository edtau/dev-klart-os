#!/bin/bash
set -eu
cd "$KLART_SOURCE"
trap 'cat evidence/session.log 2>/dev/null || true; labwc --exit' EXIT
mkdir -p "$HOME"/{Dokument,Bilder,Projekt,Hämtningar} "$HOME/.config"
printf 'XDG_DOCUMENTS_DIR="$HOME/Dokument"\nXDG_PICTURES_DIR="$HOME/Bilder"\nXDG_DOWNLOAD_DIR="$HOME/Hämtningar"\n' > "$HOME/.config/user-dirs.dirs"
echo 'KLART' > "$HOME/Läs mig.txt"
function photo() { sleep 1; grim "evidence/$1.png"; }
python3 -B tests/gui_probe.py > evidence/probe.log 2>&1 || { cat evidence/probe.log; exit 1; }
cat evidence/probe.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/probe.log; then exit 1; fi
klart desktop >evidence/session.log 2>&1 &
sleep 1
klart files
photo files
wtype -M ctrl -k t -m ctrl
sleep .3
klart settings
photo settings
wtype -M alt -k F4 -m alt
sleep .4
klart layout
photo layout
klart focus
photo focus
klart focus
photo restored
python3 - <<'PY'
from PIL import Image, ImageChops
def frame(name):
    return Image.open("evidence/"+name+".png").convert("RGB")
def diff(a,b):
    pixels = ImageChops.difference(frame(a), frame(b)).convert("L")
    return sum(pixels.histogram()[12:])/(pixels.width*pixels.height)
assert diff("files","settings") > .04
assert diff("focus","layout") > .35
assert diff("restored","layout") < .12
print("PASS layout, focus, restore")
PY
if grep -E 'Traceback|CRITICAL|Error:' evidence/session.log; then exit 1; fi
touch evidence/done
