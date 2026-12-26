#!/bin/bash
# How fast KLART's windows open (tests/open_bench.py), and what each program imports on the way.
set -eu
test "$HOME" = /home/klart && test "$(id -u)" != 0 && test "$WLR_BACKENDS" = headless || exit 1
cd "$KLART_SOURCE"
trap 'labwc --exit' EXIT
mkdir -p "$HOME"/{Dokument,Bilder,Projekt,Hämtningar} "$HOME/.config"
echo 'KLART' > "$HOME/Läs mig.txt"
# Python's own account of the imports: the slowest twelve, cumulative microseconds.
for module in ui aiwindow notesapp terminal; do
  python3 -B -X importtime -c "import sys; sys.path.insert(0, 'desktop'); import $module" 2> "evidence/import-$module.txt" > /dev/null || true
  total=$(awk -F'|' -v m="$module" '$3 ~ "^ *"m"$" {gsub(/ /,"",$2); print $2}' "evidence/import-$module.txt" | tail -1)
  echo "IMPORT ${OPEN_LABEL:-} $module total ${total:-?} us"
  sort -t'|' -k2 -n -r "evidence/import-$module.txt" | grep -v "^import time: self" | head -8 | sed "s/^import time:/IMPORT ${OPEN_LABEL:-} $module /"
done
mkdir -p /tmp/shim
printf '#!/bin/sh\ndate +%%s.%%N > /tmp/klart-fuzzel-started.new\nmv /tmp/klart-fuzzel-started.new /tmp/klart-fuzzel-started\nexec /usr/bin/fuzzel "$@"\n' > /tmp/shim/fuzzel
chmod +x /tmp/shim/fuzzel
(cd "$HOME" && KLART_WELCOME=0 exec klart desktop) > evidence/session.log 2>&1 &
for _ in $(seq 100); do
  busctl --user status se.klart.Workspace > /dev/null 2>&1 && break
  sleep .1
done
sleep 2
PATH="/tmp/shim:$PATH" python3 -B tests/open_bench.py
touch evidence/done
