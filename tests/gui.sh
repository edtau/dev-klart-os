#!/bin/bash
set -eu
test "$HOME" = /home/klart && test "$(id -u)" != 0 && test "$WLR_BACKENDS" = headless || exit 1
cd "$KLART_SOURCE"
trap 'cat evidence/session.log 2>/dev/null || true; labwc --exit' EXIT
mkdir -p "$HOME"/{Dokument,Bilder,Projekt,Hämtningar} "$HOME/.config"
printf 'XDG_DOCUMENTS_DIR="$HOME/Dokument"\nXDG_PICTURES_DIR="$HOME/Bilder"\nXDG_DOWNLOAD_DIR="$HOME/Hämtningar"\n' > "$HOME/.config/user-dirs.dirs"
echo 'KLART' > "$HOME/Läs mig.txt"
function photo() { sleep 1; grim "evidence/$1.png"; }
swaybg -i "$KLART_SOURCE/desktop/gryning.png" -m fill &
backdrop=$!
python3 -B tests/gui_bench.py previous 0.3
python3 -B tests/gui_bench.py . 0.5
python3 -B tests/search_bench.py
python3 -B tests/gui_probe.py > evidence/probe.log 2>&1 || { cat evidence/probe.log; exit 1; }
cat evidence/probe.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/probe.log; then exit 1; fi
python3 -B tests/gui_scratch.py
kill "$backdrop"
mkdir -p "$HOME"/Dokument/{Ekonomi,Manus,Resor} "$HOME"/Projekt/{Design,Källkod,Tester}
echo 'KLART OS' > "$HOME/Projekt/Planering.txt"
(cd "$HOME" && exec klart desktop) >evidence/session.log 2>&1 &
sleep 1
klart files
photo files
wtype -M ctrl -k t -m ctrl
sleep .3
klart settings
photo settings
wtype -M alt -k F4 -m alt
sleep .4
# Focus mode, the only window mode: a new program sends the previous one to the shelf.
klart files
sleep 2
photo ensam
wlrctl toplevel find app_id:se.klart.Workspace state:maximized
klart terminal &
sleep 3
photo fokus
wlrctl toplevel find app_id:se.klart.Workspace state:minimized
wlrctl toplevel find app_id:foot state:maximized
# Alt+Tab goes through the shelf and brings back the most recent window.
klart next
sleep 2
photo tillbaka
wlrctl toplevel find app_id:foot state:minimized
if wlrctl toplevel find app_id:se.klart.Workspace state:minimized; then echo 'Explorer still on the shelf'; exit 1; fi
python3 - <<'PY'
from PIL import Image, ImageChops
def frame(name):
    return Image.open("evidence/"+name+".png").convert("RGB")
def diff(a, b, box=None):
    first, second = frame(a), frame(b)
    if box:
        first, second = first.crop(box), second.crop(box)
    pixels = ImageChops.difference(first, second).convert("L")
    return sum(pixels.histogram()[12:])/(pixels.width*pixels.height)
assert diff("files","settings") > .04
assert diff("ensam","fokus") > .35, "the terminal did not take the screen"
assert diff("fokus","tillbaka") > .35, "Alt+Tab did not bring back the explorer"
# The shelf column on the left holds a picture, so it is far from empty wallpaper.
width, height = frame("fokus").size
column = (0, 0, width // 8, height // 3)
assert diff("ensam", "fokus", column) > .2, "no picture on the shelf"
print("PASS focus mode: one program in front, picture on the shelf, Alt+Tab back")
PY
if grep -E 'Traceback|CRITICAL|Error:' evidence/session.log; then exit 1; fi
touch evidence/done
