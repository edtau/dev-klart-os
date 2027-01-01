#!/bin/bash
# Run probes on Wayfire with KLART's own wayfire.ini, drawn by the processor. Only in a throwaway
# container with the privileges to load vkms (.github/workflows/vision.yml).
#   bash tests/on_wayfire.sh 1280x720 tests/thread_probe.py [more probes]
set -euo pipefail
size=$1; shift
modprobe vkms 2>/dev/null || nsenter -t 1 -m -- modprobe vkms 2>/dev/null || true
chmod 666 /dev/dri/* 2>/dev/null || true
id klart > /dev/null 2>&1 || useradd -m klart
rm -rf /tmp/seat; install -d -o klart -m 700 /tmp/seat
install -d -o klart evidence
card=$(ls /dev/dri/card* 2>/dev/null | head -1)
cat > /tmp/run.sh <<'SH'
size=$1; shift
ini=$HOME/.config/klart/wayfire.ini
python3 -B desktop/wayfire.py --write "$ini"
sed -i 's/^klart = sh .*//' "$ini"  # No desktop of its own beside the probe's.
printf '\n[output:HEADLESS-1]\nmode = %s@60000\n' "$size" >> "$ini"
export _WAYFIRE_SOCKET=$XDG_RUNTIME_DIR/klart-wayfire.socket WAYFIRE_SOCKET=$XDG_RUNTIME_DIR/klart-wayfire.socket
wayfire -c "$ini" > /tmp/seat/wayfire.log 2>&1 &
for _ in $(seq 50); do
  WAYLAND_DISPLAY=$(ls "$XDG_RUNTIME_DIR" | grep -m1 '^wayland-[0-9]*$') && break
  sleep .2
done
export WAYLAND_DISPLAY GDK_BACKEND=wayland NO_AT_BRIDGE=1
sleep 1
for probe; do
  echo "== $probe"
  timeout 300 python3 -B "$probe" || exit 1
done
SH
for probe; do test -f "$probe"; done
runuser -u klart -- env -i HOME=/home/klart PATH=/usr/bin:/bin:/usr/sbin LANG=C.UTF-8 XDG_CURRENT_DESKTOP=wayfire \
  XDG_RUNTIME_DIR=/tmp/seat WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_HEADLESS_OUTPUTS=1 \
  WLR_RENDER_DRM_DEVICE="$card" WLR_RENDERER=gles2 WLR_RENDERER_ALLOW_SOFTWARE=1 LIBGL_ALWAYS_SOFTWARE=1 \
  dbus-run-session -- sh /tmp/run.sh "$size" "$@" > /tmp/probe.log 2>&1 || { cat /tmp/probe.log; tail -30 /tmp/seat/wayfire.log; exit 1; }
grep -v 'Gtk-WARNING\|^$' /tmp/probe.log
test "$(grep -c '^PASS' /tmp/probe.log)" -ge $#
! grep -E 'Traceback|CRITICAL|Error:' /tmp/probe.log
