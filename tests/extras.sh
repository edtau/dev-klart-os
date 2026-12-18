#!/bin/bash
set -euo pipefail
trap 'labwc --exit' EXIT
test "$(id -u)" != 0
test "$WLR_BACKENDS" = headless
test "$HOME" = /home/klart
for name in mpv ristretto bluetoothctl blueman-manager system-config-printer lpstat; do
    command -v "$name"
done
test -x /usr/libexec/bluetooth/bluetoothd || test -x /usr/lib/bluetooth/bluetoothd
printf 'sjö\nsvenska\nqzxqzxqz\n' | hunspell -d sv_SE -l > /tmp/words
cat /tmp/words
test "$(cat /tmp/words)" = "qzxqzxqz"
echo "PASS Swedish dictionary and negative control"
python3 - <<'PY'
from gi.repository import Gio
for mime, desktop in (("image/png", "org.xfce.ristretto.desktop"), ("video/mp4","mpv.desktop")):
    handler = Gio.AppInfo.get_default_for_type(mime, False)
    assert handler and handler.get_id() == desktop, (mime, handler)
    print("PASS", mime, "opens with", desktop)
PY
cp desktop/gryning.png "$HOME/prov.png"
ristretto "$HOME/prov.png" &
for i in {1..30}; do
    if wlrctl toplevel list | grep -iq ristretto; then break; fi
    sleep .3
done
wlrctl toplevel list | grep -i ristretto
wtype -M alt -k F4 -m alt
echo "PASS Ristretto opens local PNG"
ffmpeg -loglevel error -f lavfi -i testsrc2=size=480x270:rate=10 -t 3 -c:v mpeg4 "$HOME/prov.mp4"
mpv --no-config --vo=wlshm --no-audio --no-terminal --title=KLART-Video "$HOME/prov.mp4" &
player=$!
for i in {1..20}; do
    if wlrctl toplevel list | grep -q KLART-Video; then break; fi
    sleep .1
done
wlrctl toplevel list | grep KLART-Video
wait "$player"
echo "PASS mpv video decoding and Wayland window"
touch evidence/probe-ok
