#!/bin/bash
# Runs inside headless Labwc as an ordinary user (screenshots.yml with themes=…): the programs that
# are not KLART's own, in some of its colour themes, started as Sök and Utforskaren start them.
# THEMES="skog:dark dampat:light c64:dark": each with its light or dark.
set -eu
cd "$KLART_SOURCE"
out=$EVIDENCE
trap 'labwc --exit' EXIT
function photo() { sleep "${2:-1.2}"; grim "$out/$1.png"; echo "SHOT $1"; }
mkdir -p "$HOME"/{Bilder,Projekt} "$HOME/.config/klart"
cp /usr/share/klart/gryning.png "$HOME/Bilder/Gryning.png"
printf 'def hej(namn):\n    """Säg hej på svenska."""\n    return f"Hej {namn}!"  # KLART\n\n\nclass Dag:\n    timmar = 24\n\n    @property\n    def natt(self):\n        return self.timmar / 2 is not None\n\n\nfor n in range(3):\n    print(hej("världen"), n * 2.5)\n' > "$HOME/Projekt/hej.py"
printf '<!doctype html><meta charset="utf-8"><title>KLART</title><body style="font-family:sans-serif;margin:4em">
<h1>Klart.</h1><p>En lugn sida i Firefox, med KLARTs färger runt omkring.</p></body>\n' > "$HOME/Projekt/sida.html"
ff="$HOME/.mozilla/firefox/klart.default-esr"
mkdir -p "$ff" && printf '[Profile0]\nName=default-esr\nIsRelative=1\nPath=klart.default-esr\nDefault=1\n\n[General]\nStartWithLastProfile=1\n' \
  > "$HOME/.mozilla/firefox/profiles.ini"
printf '%s\n' 'user_pref("browser.aboutwelcome.enabled", false);' \
  'user_pref("browser.startup.homepage_override.mstone", "ignore");' \
  'user_pref("datareporting.policy.dataSubmissionPolicyBypassNotification", true);' \
  'user_pref("browser.shell.checkDefaultBrowser", false);' > "$ff/user.js"
wtype -s 3000000 -k Shift_R > /dev/null 2>&1 &
(pipewire & sleep 0.5; wireplumber & pipewire-pulse &) > "$out/pipewire.log" 2>&1; sleep 1
mkdir -p "$HOME/.config/labwc"
ln -sf "$HOME/.config/labwc/themerc-override" /tmp/labtest/themerc-override 2> /dev/null || true

function themed() {
  exec env $(python3 -B -c 'import sys; sys.path.insert(0, "/usr/share/klart"); import model, palette
from pathlib import Path; p = model.Preferences(Path.home() / ".config/klart/preferences.json").values
palette.choose(p["theme"])
print(" ".join(f"{k}={v}" for k, v in model.app_environment(sys.argv[1], p).items()))' "$1") "$@"
}
function program() {
  local wait=$1 shot=$2; shift 2
  "$@" > "$out/$shot.log" 2>&1 &
  local pid=$!
  photo "$shot" "$wait"
  wtype -M alt -k F4 -m alt; sleep .8
  kill "$pid" 2> /dev/null || true; sleep .4
}
for entry in $THEMES; do
  key=${entry%:*} mode=${entry#*:}
  [ "$key" = klart ] && key=""
  echo "{\"appearance\": \"$mode\", \"flat\": true, \"tint\": false, \"theme\": \"$key\"}" > "$HOME/.config/klart/preferences.json"
  (cd "$HOME" && KLART_WELCOME=0 exec klart desktop) > "$out/session.log" 2>&1 &
  desktop=$!
  for _ in $(seq 100); do busctl --user status se.klart.Workspace > /dev/null 2>&1 && break; sleep .1; done
  sleep 2
  t="${entry/:/-}"
  # The desktop writes every program's colours when they change, as in Inställningar.
  klart appearance "$([ "$mode" = dark ] && echo light || echo dark)"; sleep 1.5
  klart appearance "$mode"; sleep 2
  program 10 "$t-vscodium" codium --no-sandbox --disable-gpu "$HOME/Projekt/hej.py"
  pkill -f /usr/share/codium 2> /dev/null || true; sleep .5
  program 4 "$t-ristretto" themed ristretto "$HOME/Bilder/Gryning.png"
  program 5 "$t-mypaint" themed mypaint
  program 5 "$t-pencil2d" pencil2d
  program 8 "$t-pitivi" themed pitivi
  program 4 "$t-ljud" themed pavucontrol
  program 4 "$t-skrivare" themed system-config-printer
  program 3 "$t-skarmar" themed wdisplays
  program 3 "$t-qt" qt5ct
  program 9 "$t-firefox" env MOZ_ENABLE_WAYLAND=1 firefox-esr --new-instance --profile "$ff" "file://$HOME/Projekt/sida.html"
  pkill -f firefox-esr 2> /dev/null || true; sleep .5
  program 3 "$t-mpv" mpv --vo=wlshm --force-window=yes --keep-open=yes --image-display-duration=inf \
    --script-opts-append=osc-visibility=always "$HOME/Bilder/Gryning.png"
  emu gtk > "$out/emu.log" 2>&1 &
  for _ in $(seq 40); do wlrctl toplevel find app_id:se.edtau.Emu 2> /dev/null && break; sleep .5; done
  photo "$t-spel" 2
  pkill -f 'emu gtk' || true; sleep .5
  kill "$desktop" 2> /dev/null || true
  pkill -x swaybg 2> /dev/null || true
  for _ in $(seq 50); do busctl --user status se.klart.Workspace > /dev/null 2>&1 || break; sleep .1; done
  sleep .5
done
touch "$out/done"
