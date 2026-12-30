#!/bin/bash
# Runs inside headless Labwc as an ordinary user and photographs every part of KLART.
set -eu
cd "$KLART_SOURCE"
out=$EVIDENCE
trap 'labwc --exit' EXIT
function photo() { sleep "${2:-1.2}"; grim "$out/$1.png"; echo "SHOT $1"; }
mkdir -p "$HOME"/{Dokument/{Ekonomi,Manus,Resor},Bilder,Hämtningar,Projekt/{Design,Källkod}} "$HOME/.config"
printf 'XDG_DOCUMENTS_DIR="$HOME/Dokument"\nXDG_PICTURES_DIR="$HOME/Bilder"\nXDG_DOWNLOAD_DIR="$HOME/Hämtningar"\n' > "$HOME/.config/user-dirs.dirs"
echo 'KLART OS' > "$HOME/Projekt/Planering.txt"
echo 'Budget' > "$HOME/Dokument/Ekonomi/Budget 2027.ods"
echo 'Kapitel 1' > "$HOME/Dokument/Manus/Kapitel 1.odt"
cp "/usr/share/klart/gryning.png" "$HOME/Bilder/Gryning.png"
python3 -B - <<'PY'
from pathlib import Path
home = Path.home() / "Spel"
prg = bytearray([0xEA]) * 16384
prg[0:3] = bytes([0x4C, 0x00, 0xC0])
prg[0x3FFA:0x4000] = bytes([0x00, 0xC0] * 3)
for name, data in {"amiga/Turrican II.adf": bytes(901120), "amiga/Lotus (Disk 1 of 2).adf": bytes(901120),
                   "amiga/Lotus (Disk 2 of 2).adf": bytes(901120), "c64/Giana Sisters.d64": bytes(174848),
                   "nes/Slinga.nes": b"NES\x1a\x01\x01\x00\x00" + bytes(8) + prg + bytes(8192),
                   "dos/Prov/RUN.BAT": b"exit\r\n"}.items():
    path = home / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
PY
swaybg -i /usr/share/klart/gryning.png -m fill &
python3 -B tests/gui_tour.py "$out"
# The running desktop: background, minimized windows and the file index for search.
mkdir -p "$HOME/.config/klart" && echo '{"appearance": "light"}' > "$HOME/.config/klart/preferences.json"  # Same photos day and night.
(cd "$HOME" && KLART_WELCOME=0 exec klart desktop) > "$out/session.log" 2>&1 &  # The sheet is photographed on its own.
for _ in $(seq 50); do test -s "$HOME/.cache/klart/filnamn.idx" && break; sleep 0.2; done
# A keyboard that stays: headless Labwc has none, and the first key of a new one may be lost.
wtype -s 3000000 -k Shift_R > /dev/null 2>&1 &
keyboard=$!
trap 'kill $keyboard; labwc --exit' EXIT
sleep 1
photo 01-skrivbord
# KLART's first start: one sheet with five keys (welcome.py), here opened by hand.
klart welcome & photo 02-valkommen 2
# Closed by name: Escape needs the keyboard, which the sheet does not always have here.
wlrctl toplevel close "title:Välkommen till KLART" || wtype -k Escape
sleep 0.8
klart search & photo 30-sok
wtype amiga; photo 31-sok-amiga 0.8
wtype -k Escape; sleep 0.5
klart search & sleep 1.2; wtype plan; photo 32-sok-filer 0.8
wtype -k Escape; sleep 0.5
klart search & sleep 1.2; wtype inst; photo 33-sok-installningar 0.8
wtype -k Escape; sleep 0.5
klart power & photo 34-strom
wtype -k Escape; sleep 0.5
klart-spela "$HOME/Spel/c64/Giana Sisters.d64" < /dev/null & photo 35-c64-utan-rom 2.5
wtype -k Escape; sleep 0.5
# Super + F1 shows every shortcut. A ? in the search asks the AI; here without a model, so it waits.
wtype -M logo -k F1 -m logo; photo 48-kortkommandon 3
wtype -M alt -k F4 -m alt; sleep 0.8
klart search & sleep 1.2; wtype '? hur byter jag skrivare'; photo 49-sok-fraga 0.8
wtype -k Return; photo 49-ai-fran-sok 4
wtype -M alt -k F4 -m alt; sleep 0.8
# Windows keep their own size. Holding Alt shows the switcher with pictures and numbers.
klart files & sleep 2.5; photo 36-utforskaren
klart terminal & sleep 2.5; photo 37-terminal-ovanpa
klart notes & sleep 3; photo 38-tre-fonster
wtype -M alt -k Tab -s 2000 -m alt & sleep .2; grim "$out/39-alt-tab.png"; echo "SHOT 39-alt-tab"; sleep 2.5
for window in $(seq 4); do wtype -M alt -k F4 -m alt; sleep 0.6; done
# KLART Terminal: colours that read in daylight, tabs once there are two, then at night.
klart terminal & sleep 2.5
wtype 'cd ~/Projekt && ls --color=always /usr/share/klart | head -5; printf "\e[31mröd \e[32mgrön \e[33mgul \e[34mblå \e[35mlila \e[36mcyan \e[1;90mgrå\e[0m\n"'
wtype -k Return; photo 47-terminal 1.2
wtype -M ctrl -M shift -k f -m shift -m ctrl; sleep 0.5; wtype 'grön'; photo 47-terminal-sok 1
wtype -k Escape; sleep 0.5
wtype -M ctrl -M shift -k t -m shift -m ctrl; sleep 0.8; wtype 'cd ~/Bilder'; wtype -k Return; photo 47-terminal-flikar 1
klart appearance dark; photo 47-terminal-morkt 2
# Genomskinlig terminal, as turned on in Inställningar: at night and by day.
function terminal_glass() {
  python3 -c "import json, pathlib, sys
p = pathlib.Path.home() / '.config/klart/preferences.json'
d = json.loads(p.read_text()) if p.exists() else {}
d['terminal_glass'] = sys.argv[1] == 'on'
p.write_text(json.dumps(d))" "$1"
}
terminal_glass on; photo 47-terminal-genomskinlig-morkt 2
klart appearance light; sleep 1.5; terminal_glass on; photo 47-terminal-genomskinlig 1.5
terminal_glass off; sleep 1.5
wtype -M alt -k F4 -m alt; sleep 0.8
# One program per job, all in KLART's colours.
printf 'def hej(namn):\n    """Säg hej på svenska."""\n    return f"Hej {namn}!"  # KLART\n\n\nfor n in range(3):\n    print(hej("världen"), n * 2.5)\n' > "$HOME/Projekt/Källkod/hej.py"
function program() {
  local wait=$1 shot=$2; shift 2
  "$@" > "$out/$shot.log" 2>&1 &
  local pid=$!
  photo "$shot" "$wait"
  wtype -M alt -k F4 -m alt; sleep 1
  kill "$pid" 2>/dev/null || true; sleep 0.5
}
# VSCodium (Electron) through Xwayland, as on KLART; no sandbox or GPU in a CI container.
program 12 40-vscodium codium --no-sandbox --disable-gpu "$HOME/Projekt/Källkod/hej.py"
pkill -f /usr/share/codium 2>/dev/null || true; sleep 0.5
program 3 41-anteckningar klart notes
program 5 42-mypaint mypaint
program 5 43-pencil2d pencil2d
# The rest of the ISO's programs, each started with the environment KLART's search gives it.
function themed() {
  exec env $(python3 -B -c 'import sys; sys.path.insert(0, "/usr/share/klart"); import model
from pathlib import Path; p = model.Preferences(Path.home() / ".config/klart/preferences.json").values
print(" ".join(f"{k}={v}" for k, v in model.app_environment(sys.argv[1], p).items()))' "$1") "$@"
}
printf '<!doctype html><meta charset="utf-8"><title>KLART</title><body style="font-family:sans-serif;margin:4em">
<h1>Klart.</h1><p>En lugn sida i Firefox, med KLARTs färger runt omkring.</p></body>\n' > "$HOME/Projekt/sida.html"
# A Firefox profile as Firefox makes it on first start; the running desktop puts KLART's look in it.
ff="$HOME/.mozilla/firefox/klart.default-esr"
mkdir -p "$ff" && printf '[Profile0]\nName=default-esr\nIsRelative=1\nPath=klart.default-esr\nDefault=1\n\n[General]\nStartWithLastProfile=1\n' \
  > "$HOME/.mozilla/firefox/profiles.ini"
printf '%s\n' 'user_pref("browser.aboutwelcome.enabled", false);' \
  'user_pref("browser.startup.homepage_override.mstone", "ignore");' \
  'user_pref("datareporting.policy.dataSubmissionPolicyBypassNotification", true);' \
  'user_pref("browser.shell.checkDefaultBrowser", false);' > "$ff/user.js"
sleep 3; ls "$ff/chrome" | sed 's/^/FIREFOX_CHROME /'; head -3 "$ff/user.js" | sed 's/^/FIREFOX_USERJS /' 
program 4 70-ristretto themed ristretto "$HOME/Bilder/Gryning.png"
# Sound as on KLART: PipeWire with its PulseAudio side, no sound card here.
(pipewire & sleep 0.5; wireplumber & pipewire-pulse &) > "$out/pipewire.log" 2>&1; sleep 1.5
program 4 71-ljud themed pavucontrol
program 4 74-skrivare themed system-config-printer
program 3 75-skarmar themed wdisplays
program 3 76-qt-farger qt5ct
program 10 77-firefox env MOZ_ENABLE_WAYLAND=1 firefox-esr --new-instance --profile "$ff" "file://$HOME/Projekt/sida.html"
pkill -f firefox-esr 2>/dev/null || true; sleep 0.5
program 3 78-mpv mpv --vo=wlshm --force-window=yes --keep-open=yes --image-display-duration=inf \
  --script-opts-append=osc-visibility=always "$HOME/Bilder/Gryning.png"
# Started with the environment search gives it, as a person starts it.
program 9 44-pitivi env $(python3 -B -c 'import sys; sys.path.insert(0, "/usr/share/klart"); import model
from pathlib import Path; p = model.Preferences(Path.home() / ".config/klart/preferences.json").values
print(" ".join(f"{k}={v}" for k, v in model.app_environment("pitivi", p).items()))') pitivi
ls /usr/share/pitivi/ui 2>/dev/null | tr '\n' ' ' | sed 's/^/PITIVI_LS /'; echo
grep -rn -i "welcome\|greeter\|logo\|pixel.size\|icon.name" /usr/share/pitivi/ui/greeter*.ui /usr/lib/python3/dist-packages/pitivi/greeterperspective.py 2>/dev/null | head -40 | sed 's/^/PITIVI_UI /'
python3 -B -c 'from gi.repository import Gio; from pathlib import Path; Gio.File.new_for_path(str(Path.home() / "Projekt/Planering.txt")).trash(None)'
klart trash > "$out/45-papperskorg.log" 2>&1 &
photo 45-papperskorg 2.5
# Radera för alltid asks first, in words, with Avbryt in focus.
wtype -k Delete; photo 45-papperskorg-radera 1.2
wtype -k Escape; sleep 0.5
wtype -M alt -k F4 -m alt; sleep 1
program 3 46-ai klart ai
emu gtk > "$out/emu.log" 2>&1 &
for _ in $(seq 40); do wlrctl toplevel find app_id:se.edtau.Emu 2>/dev/null && break; sleep 0.5; done
photo 50-spel 2
kill %emu 2>/dev/null || pkill -f 'emu gtk' || true; sleep 1
klart appearance dark; sleep 1.5  # Through the desktop, as Inställningar and the clock do.
emu gtk >> "$out/emu.log" 2>&1 &
for _ in $(seq 40); do wlrctl toplevel find app_id:se.edtau.Emu 2>/dev/null && break; sleep 0.5; done
photo 51-spel-morkt 2
pkill -f 'emu gtk' || true
touch "$out/done"
