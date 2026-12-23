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
# Thunderbird's profile as Thunderbird makes it on first start; KLART puts its look in it.
mkdir -p "$HOME/.thunderbird/klart.default-esr"
printf '[Profile0]\nName=default-esr\nIsRelative=1\nPath=klart.default-esr\nDefault=1\n\n[General]\nStartWithLastProfile=1\n' \
  > "$HOME/.thunderbird/profiles.ini"
(cd "$HOME" && KLART_WELCOME=0 exec klart desktop) > "$out/session.log" 2>&1 &  # The sheet is photographed on its own.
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
ls "$HOME/.thunderbird/klart.default-esr/chrome" 2>&1 | sed 's/^/THUNDERBIRD_CHROME /'
program 8 70-thunderbird thunderbird --profile "$HOME/.thunderbird/klart.default-esr" --no-remote
program 3 71-zathura zathura "$HOME/prov.pdf"
program 4 72-keepassxc keepassxc
# GIMP's own names for its settings, so KLART's gimprc uses the right ones (welcome, last run).
gimp-console --dump-gimprc 2>/dev/null | grep -n -i -B1 -A1 "welcome\|config-version" | sed 's/^/GIMPRC_DUMP /'
gimp --version | sed 's/^/GIMP_VERSION /'
program 10 73-gimp gimp --no-splash
grep -i "welcome\|config-version\|theme\|parse\|error" "$out/73-gimp.log" | head -8 | sed 's/^/GIMP_LOG /'
grep -i "welcome\|config-version\|theme" "$HOME/.config/GIMP/3.0/gimprc" | sed 's/^/GIMPRC_AFTER /'
program 8 74-inkscape inkscape
program 12 75-krita krita --nosplash
program 10 76-blender blender
program 6 77-audacity audacity
program 8 78-obs env QT_QPA_PLATFORMTHEME=qt6ct obs  # As KLART starts it (model.app_environment).
obs --version 2>/dev/null | sed 's/^/OBS_VERSION /'
for f in global.ini user.ini; do sed "s/^/OBS_INI $f /" "$HOME/.config/obs-studio/$f" 2>/dev/null | grep -i "firstrun\|theme\|lastversion"; done
program 3 79-xarchiver xarchiver
# Godot 4: a small project, opened in the editor (OpenGL, since there is no GPU here).
mkdir -p "$HOME/Spel/prov"
printf 'config_version=5\n\n[application]\n\nconfig/name="Prov"\n' > "$HOME/Spel/prov/project.godot"
echo "=== godot before: $(ls "$HOME/.config/godot" 2>&1 | tr '\n' ' ')"
program 25 81-godot godot --rendering-driver opengl3 -e --path "$HOME/Spel/prov"
pkill -f Godot_v 2>/dev/null; pkill -x godot 2>/dev/null; sleep 1
echo "=== godot after: $(ls "$HOME/.config/godot" 2>&1 | tr '\n' ' ')"
grep -h "interface/theme" "$HOME"/.config/godot/editor_settings-*.tres | sed "s/^/GODOT /"
# Diskar (gnome-disks) needs the udisks2 service, which a CI container has no system bus for.
# Blender's look comes from KLART's startup script: check it applied, without a GPU.
version=$(ls /usr/share/blender | grep -E '^[0-9]' | head -1)
blender -b --python-expr 'import bpy; t = bpy.context.preferences.themes[0]; print("BLENDER_THEME", tuple(round(v, 3) for v in t.view_3d.space.gradients.high_gradient), t.user_interface.wcol_menu_back.roundness, tuple(round(v, 3) for v in t.user_interface.wcol_text.inner))' 2>&1 | grep BLENDER_THEME || echo "BLENDER_THEME unavailable"
touch "$out/done"
