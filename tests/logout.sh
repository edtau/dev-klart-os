#!/bin/sh
# Logga ut in a real KLART session on Wayfire: klart-session, klart-vakt and the desktop, started as at
# login. Run only in wayfire-probe.yml, as an ordinary user with a bus of its own (dbus-run-session).
# A program that will not close stops it. Then the session ends at once, in order, and Labwc does not
# start in its place, however short the session was.
set -eu
seat=$XDG_RUNTIME_DIR
log=$HOME/session.txt
mkdir -p "$HOME/bin"
export PATH="$HOME/bin:$PATH" KLART_WELCOME=0
printf '#!/bin/sh\ncat > /dev/null\necho "Logga ut"\n' > "$HOME/bin/fuzzel"  # Answers every question with yes.
printf '#!/bin/sh\necho LABWC >> "%s"\n' "$log" > "$HOME/bin/labwc"
chmod +x "$HOME/bin/fuzzel" "$HOME/bin/labwc"
: > "$log"

fail() {
    echo "FAIL $1"
    ps -u "$(id -u)" -o pid,ppid,etimes,stat,args
    grep -v '^EE .*compound-option' "$HOME/.local/state/klart/wayfire.log" | tail -15
    tail -20 "$HOME/.local/state/klart/session.log"
    cat "$log"
    exit 1
}
wait_for() {  # wait_for SECONDS WHAT COMMAND …
    seconds=$1 what=$2; shift 2
    n=0
    until "$@" > /dev/null 2>&1; do
        n=$((n + 1)); [ "$n" -lt $((seconds * 5)) ] || fail "$what"
        sleep .2
    done
}
desktop_answers() { busctl --user --timeout=2 introspect se.klart.Workspace /se/klart/Workspace; }
display() { ls "$seat" | grep -m1 '^wayland-[0-9]*$'; }
ended() { ! kill -0 "$session" 2>/dev/null; }
start() {
    rm -f "$seat"/wayland-*
    unset WAYLAND_DISPLAY
    (klart-session; echo "slutkod $?" >> "$log") > "$HOME/out.txt" 2>&1 &
    session=$!
    wait_for 30 "no Wayland display" display
    WAYLAND_DISPLAY=$(display); export WAYLAND_DISPLAY
    wait_for 30 "the desktop does not answer" desktop_answers
}

start
pgrep -u "$(id -u)" -x wayfire > /dev/null || fail "this is not Wayfire"
cat > "$HOME/osparat.py" <<'PY'
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
asked = []
window = Gtk.Window(title="Osparat")
window.connect("delete-event", lambda *_: asked.append(1) or len(asked) == 1)
window.connect("destroy", Gtk.main_quit)
window.show_all()
Gtk.main()
PY
klart files
python3 "$HOME/osparat.py" &
wait_for 10 "the windows did not open" sh -c 'wlrctl toplevel list | grep -q Osparat && wlrctl toplevel list | grep -q Utforskaren'
klart logout
sleep 7
ended && fail "the session ended over a window that would not close"
wlrctl toplevel list | grep -q Osparat || fail "the window that would not close is gone"
wlrctl toplevel list | grep -q Utforskaren && fail "Utforskaren did not close"
echo "PASS a window with something to save stops Logga ut"
klart logout
wait_for 10 "the session does not end" ended
sleep 4  # Long enough for klart-vakt to start the desktop again, if it thought it had failed.
grep -q "slutkod 0" "$log" || fail "klart-session ended with an error"
grep -q LABWC "$log" && fail "Labwc started after Logga ut"
pgrep -u "$(id -u)" -f 'klart-vakt|ui.py desktop' > /dev/null && fail "the desktop is still running"
grep -q "startar om det" "$HOME/.local/state/klart/session.log" && fail "klart-vakt took it for a crash"
echo "PASS Logga ut ends the session on Wayfire in order, and Labwc does not take its place"

start  # And in again. The title bar's menu: is there one on Wayfire?
klart files
wait_for 10 "Utforskaren did not open" sh -c 'wlrctl toplevel list | grep -q Utforskaren'
sleep 2
grim "$HOME/fore.png"
wlrctl pointer move -5000 -5000; wlrctl pointer move 420 "${TITLE_Y:-24}"; sleep .3
wlrctl pointer click right; sleep 1
grim "$HOME/efter.png"
klart logout
wait_for 10 "the second session does not end" ended
echo "PASS logging in again works, and out"
