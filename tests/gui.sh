#!/bin/bash
set -eu
cd "$KLART_SOURCE"
trap 'labwc --exit' EXIT
mkdir -p "$HOME"/{Dokument,Bilder,Projekt,Hämtningar} "$HOME/.config"
printf 'XDG_DOCUMENTS_DIR="$HOME/Dokument"\nXDG_PICTURES_DIR="$HOME/Bilder"\nXDG_DOWNLOAD_DIR="$HOME/Hämtningar"\n' > "$HOME/.config/user-dirs.dirs"
echo 'KLART' > "$HOME/Läs mig.txt"
function workspace() { python3 -B desktop/ui.py "$@"; }
function photo() { sleep 1; grim "evidence/$1.png"; }
workspace desktop >evidence/session.log 2>&1 &
sleep 1
workspace files
photo files
wtype -M ctrl -k t -m ctrl
sleep .3
workspace settings
photo settings
wtype -M alt -k F4 -m alt
sleep .4
workspace layout
photo layout
workspace focus
photo focus
workspace focus
sleep 1
cat evidence/session.log
! grep -E 'Traceback|CRITICAL|Error:' evidence/session.log
touch evidence/done
