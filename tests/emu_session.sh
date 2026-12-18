#!/bin/bash
# Runs inside headless Labwc as an ordinary user: the KLART emu window must open.
set -u
out=${EVIDENCE:?}
emu gtk > "$out/emu.log" 2>&1 &
pid=$!
for _ in $(seq 1 40); do
  if wlrctl toplevel find app_id:se.edtau.Emu 2>/dev/null; then break; fi
  sleep 0.5
done
sleep 1
if kill -0 "$pid" 2>/dev/null && wlrctl toplevel find app_id:se.edtau.Emu; then
  grim "$out/emu.png" && echo "PASS emu GTK4 window opened in Labwc"
  touch "$out/window-ok"
else
  echo "FAIL emu window"; cat "$out/emu.log"
fi
kill "$pid" 2>/dev/null
labwc --exit
