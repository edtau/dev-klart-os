#!/bin/bash
# Runs inside headless Labwc as an ordinary user: KLART's own windows and Ristretto in each colour
# theme (palette.THEMES, chosen in the preferences as in Inställningar), on its own plain background.
set -eu
cd "$KLART_SOURCE"
out=$EVIDENCE
trap 'labwc --exit' EXIT
function photo() { sleep "${2:-1.2}"; grim "$out/$1.png"; echo "SHOT $1"; }
function close() { wtype -M alt -k F4 -m alt; sleep 0.8; }
mkdir -p "$HOME"/{Dokument/{Ekonomi,Manus,Resor},Bilder,Hämtningar,Projekt/{Design,Källkod}} "$HOME/.config/klart"
printf 'XDG_DOCUMENTS_DIR="$HOME/Dokument"\nXDG_PICTURES_DIR="$HOME/Bilder"\nXDG_DOWNLOAD_DIR="$HOME/Hämtningar"\n' > "$HOME/.config/user-dirs.dirs"
echo 'KLART OS' > "$HOME/Projekt/Planering.txt"
echo 'Budget' > "$HOME/Dokument/Ekonomi/Budget 2027.ods"
cp /usr/share/klart/gryning.png "$HOME/Bilder/Gryning.png"
note="$HOME/Anteckningar/Min vecka/Att göra/Veckan.md"  # Notebook, section, page (notes.py).
mkdir -p "${note%/*}"
printf '# Veckan\n\n- [x] Handla\n- [ ] Ring mamma\n- [ ] Skriva kapitel 3\n\nLugnt tempo, en sak i taget.\n' > "$note"
# The title bars: Labwc here reads /tmp/labtest, so the desktop's own theme file is linked in;
# the desktop asks Labwc to read it again whenever it writes it.
mkdir -p "$HOME/.config/labwc"
ln -sf "$HOME/.config/labwc/themerc-override" /tmp/labtest/themerc-override 2> /dev/null || true
for theme in ${THEMES:-klart lugn dampat ljusning pigg fokus ogonvila kvallsvila nordljus c64 amiga}; do
  # Chosen as in Inställningar: the theme in the preferences every program reads.
  key=$theme; [ "$key" = klart ] && key=""
  echo "{\"appearance\": \"light\", \"flat\": true, \"tint\": false, \"theme\": \"$key\"}" > "$HOME/.config/klart/preferences.json"
  (cd "$HOME" && KLART_WELCOME=0 exec klart desktop) > "$out/session-$theme.log" 2>&1 &
  desktop=$!
  for _ in $(seq 100); do busctl --user status se.klart.Workspace > /dev/null 2>&1 && break; sleep 0.1; done
  sleep 1.5
  klart files & photo "$theme-1-hem" 2.5
  close
  klart settings & photo "$theme-2-installningar" 2.5
  # wlrctl moves and scrolls in pixels, relative: to the corner, then over the settings themselves.
  wlrctl pointer move -3000 -3000 || true
  wlrctl pointer move 560 420 || true
  for _ in 1 2 3; do wlrctl pointer scroll 100 0 || true; sleep .15; done
  photo "$theme-2b-fargtema" 1
  for _ in 1 2 3; do wlrctl pointer scroll 100 0 || true; sleep .15; done
  photo "$theme-2c-fargtema" 1
  close
  klart search & sleep 1.2; wtype in; photo "$theme-3-sok" 0.8
  wtype -k Escape; sleep 0.5
  klart terminal & sleep 2.5
  wtype 'ls --color=always ~ ; printf "\e[31mröd \e[32mgrön \e[33mgul \e[34mblå \e[35mlila \e[36mcyan \e[1;90mgrå\e[0m\n"'
  wtype -k Return; photo "$theme-4-terminal" 1.2
  close
  klart ai & photo "$theme-5-ai" 3
  close
  klart notes "$note" & photo "$theme-6-anteckningar" 3
  close
  klart files & sleep 2; klart notes "$note" & sleep 2.5; klart terminal & photo "$theme-7-tre-fonster" 2.5
  close; close; close
  ristretto "$HOME/Bilder/Gryning.png" > /dev/null 2>&1 & photo "$theme-9-ristretto" 3
  pkill -x ristretto 2> /dev/null || true; sleep 0.5
  klart appearance dark; sleep 1.5
  klart files & photo "$theme-8-hem-morkt" 2.5
  close
  kill "$desktop" 2> /dev/null || true
  pkill -x swaybg 2> /dev/null || true
  for _ in $(seq 50); do busctl --user status se.klart.Workspace > /dev/null 2>&1 || break; sleep 0.1; done
  sleep 0.5
done
touch "$out/done"
