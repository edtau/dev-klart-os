#!/bin/bash
# Frosted glass as KLART draws it on real hardware: Wayfire blurring behind KLART's own windows
# (desktop/wayfire.py), Utforskaren, Inställningar, Anteckningar and the see-through terminal,
# light and dark. Run inside Wayfire by .github/workflows/glass.yml; photos in $1.
set -u
out=$1
function photo() { sleep "${2:-1.2}"; grim "$out/$1.png"; echo "SHOT $1"; }
function prefs() {
  python3 -c "import json, pathlib, sys
p = pathlib.Path.home() / '.config/klart/preferences.json'
d = json.loads(p.read_text()) if p.exists() else {}
d.update(json.loads(sys.argv[1]))
p.write_text(json.dumps(d))" "$1"
}
mkdir -p "$HOME"/{Dokument/{Ekonomi,Manus},Bilder,Hämtningar,Projekt/{Design,Källkod}} "$HOME/.config/klart"
printf 'XDG_DOCUMENTS_DIR="$HOME/Dokument"\nXDG_PICTURES_DIR="$HOME/Bilder"\nXDG_DOWNLOAD_DIR="$HOME/Hämtningar"\n' > "$HOME/.config/user-dirs.dirs"
echo 'KLART OS' > "$HOME/Projekt/Planering.txt"
cp /usr/share/klart/gryning.png "$HOME/Bilder/Gryning.png"
echo '{"appearance": "light", "glass": true}' > "$HOME/.config/klart/preferences.json"
swaybg -i /usr/share/klart/gryning.png -m fill &
(cd "$HOME" && KLART_WELCOME=0 exec klart desktop) > "$out/session.log" 2>&1 &
sleep 4
klart files & photo g1-utforskaren 3
klart settings & photo g2-installningar 2.5
wtype -M alt -k F4 -m alt; sleep 1
klart notes & photo g3-anteckningar 3
wtype -M alt -k F4 -m alt; sleep 1
prefs '{"terminal_glass": true}'
klart terminal & sleep 2.5
wtype 'ls /usr/share/klart | head -6'; wtype -k Return; photo g4-terminal 1.5
klart appearance dark; sleep 1.5; prefs '{"terminal_glass": true}'; photo g5-terminal-morkt 2
wtype -M alt -k F4 -m alt; sleep 1
klart files & photo g6-utforskaren-morkt 3
touch "$out/done"
