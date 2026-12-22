#!/bin/bash
# Runs inside headless Labwc as an ordinary user: KLART writes its look for the store's programs,
# then each program is opened and photographed. A program that cannot start here (no GPU) is
# noted and skipped, not hidden.
set -u
cd "$KLART_SOURCE"
out=$EVIDENCE
trap 'labwc --exit' EXIT
mkdir -p "$HOME/.config/klart" && echo '{"appearance": "light"}' > "$HOME/.config/klart/preferences.json"
swaybg -i /usr/share/klart/gryning.png -m fill &
(cd "$HOME" && exec klart desktop) > "$out/session.log" 2>&1 &
for _ in $(seq 60); do test -f "$HOME/.config/zathura/klart-colors" && break; sleep 0.25; done
echo "CONFIG files KLART wrote:"
find "$HOME/.config" "$HOME/.local/share" -newer "$HOME/.config/klart/preferences.json" -type f | sort | sed 's/^/CONFIG /'
for f in zathura/zathurarc keepassxc/keepassxc.ini audacity/audacity.cfg obs-studio/global.ini kritarc GIMP/3.0/gimprc; do
  echo "=== $f"; cat "$HOME/.config/$f" 2>/dev/null | head -5
done
printf '%%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj 3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]>>endobj\ntrailer<</Root 1 0 R>>\n' > "$HOME/prov.pdf"
function program() {
  local wait=$1 shot=$2; shift 2
  "$@" > "$out/$shot.log" 2>&1 &
  local pid=$!
  sleep "$wait"
  if kill -0 "$pid" 2>/dev/null; then grim "$out/$shot.png"; echo "SHOT $shot"; else echo "SKIP $shot (exited, see log)"; tail -3 "$out/$shot.log"; fi
  wtype -M alt -k F4 -m alt; sleep 1
  kill "$pid" 2>/dev/null; sleep 0.5; pkill -f "$1" 2>/dev/null; sleep 0.5
}
mkdir -p "$HOME/tb"
program 8 70-thunderbird thunderbird --profile "$HOME/tb" --no-remote
program 3 71-zathura zathura "$HOME/prov.pdf"
program 4 72-keepassxc keepassxc
program 10 73-gimp gimp --no-splash
program 8 74-inkscape inkscape
program 12 75-krita krita --nosplash
program 10 76-blender blender
program 6 77-audacity audacity
program 8 78-obs obs
program 3 79-xarchiver xarchiver
program 3 80-diskar gnome-disks
# Blender's look comes from KLART's startup script: check it applied, without a GPU.
version=$(ls /usr/share/blender | grep -E '^[0-9]' | head -1)
blender -b --python-expr 'import bpy; t = bpy.context.preferences.themes[0]; print("BLENDER_THEME", tuple(round(v, 3) for v in t.view_3d.space.gradients.high_gradient), t.user_interface.wcol_menu_back.roundness, tuple(round(v, 3) for v in t.user_interface.wcol_text.inner))' 2>&1 | grep BLENDER_THEME || echo "BLENDER_THEME unavailable"
echo "DEBUG gimp themes: $(ls /usr/share/gimp/3.0/themes 2>&1 | tr '\n' ' ')"
echo "DEBUG blender share: $(ls /usr/share/blender 2>&1 | tr '\n' ' ') config: $(ls "$HOME/.config/blender" 2>&1 | tr '\n' ' ')"
echo "DEBUG audacity: $(grep -i theme "$HOME/.config/audacity/audacity.cfg" 2>&1 | tr '\n' ' ') $(ls "$HOME/.config/audacity" "$HOME/.audacity-data" 2>&1 | tr '\n' ' ')"
echo "DEBUG gimp man: $(zcat /usr/share/man/man5/gimprc*.5.gz 2>/dev/null | grep -i -A2 "theme" | tr '\n' ' ' | cut -c1-600)"
echo "DEBUG gimprc: $(grep -i theme "$HOME/.config/GIMP/3.0/gimprc" 2>&1 | tr '\n' ' ')"
echo "DEBUG inkscape: $(grep -o '<group id="theme"[^>]*' "$HOME/.config/inkscape/preferences.xml" 2>&1)"
touch "$out/done"
