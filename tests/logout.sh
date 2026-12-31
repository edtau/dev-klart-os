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
printf '#!/bin/sh\ncat > /dev/null\necho "Logga ut"\n' > "$HOME/bin/fuzzel"  # The question in reserve: yes.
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
log_out() {  # The question in Sök's panel: past Avbryt, to Logga ut.
    klart logout
    sleep 1
    wtype -k Shift_L -s 300 -k Down -s 200 -k Return -s 200 -k Shift_R || true
}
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
KLART_RESERV=1 klart logout
sleep 7
ended && fail "the session ended over a window that would not close"
wlrctl toplevel list | grep -q Osparat || fail "the window that would not close is gone"
wlrctl toplevel list | grep -q Utforskaren && fail "Utforskaren did not close"
echo "PASS a window with something to save stops Logga ut"
klart logout; sleep 1  # Enter alone is Avbryt.
wtype -k Shift_L -s 300 -k Return -s 200 -k Shift_R; sleep 3
ended && fail "the session ended on Avbryt"
log_out
wait_for 10 "the session does not end" ended
sleep 4  # Long enough for klart-vakt to start the desktop again, if it thought it had failed.
grep -q "slutkod 0" "$log" || fail "klart-session ended with an error"
grep -q LABWC "$log" && fail "Labwc started after Logga ut"
ps -u "$(id -u)" -o stat,args | grep -v '^Z' | grep -q '[k]lart-vakt\|[u]i.py desktop' && fail "the desktop is still running"
grep -q "startar om det" "$HOME/.local/state/klart/session.log" && fail "klart-vakt took it for a crash"
echo "PASS Logga ut ends the session on Wayfire in order, and Labwc does not take its place"

start  # And in again. Frosted glass: stripes behind a KLART window must not be seen as stripes in it.
grep "Failed to parse condition" "$HOME/.local/state/klart/wayfire.log" && fail "Wayfire cannot read a rule in wayfire.ini"
cat > "$HOME/rander.py" <<'PY'
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
window = Gtk.Window(title="Ränder")
area = Gtk.DrawingArea()


def draw(widget, cr):
    for x in range(0, widget.get_allocated_width(), 12):
        cr.set_source_rgb(*((1, 1, 1) if x // 12 % 2 else (0, 0, 0)))
        cr.rectangle(x, 0, 12, widget.get_allocated_height())
        cr.fill()


area.connect("draw", draw)
window.add(area)
window.fullscreen()
window.show_all()
Gtk.main()
PY
python3 "$HOME/rander.py" &
wait_for 10 "the stripes did not open" sh -c 'wlrctl toplevel list | grep -q Ränder'
sleep 1
klart files
wait_for 10 "Utforskaren did not open" sh -c 'wlrctl toplevel list | grep -q Utforskaren'
sleep 3
grim "$HOME/glas.png"
wlrctl toplevel list
# The title bar's menu: Wayfire has none, so KLART shows its own (widgets.CombinedHeader).
wlrctl pointer move -5000 -5000; wlrctl pointer move 300 "${TITLE_Y:-42}"; sleep .3
wlrctl pointer click right; sleep 1
grim "$HOME/meny.png"
cmp -s "$HOME/glas.png" "$HOME/meny.png" && fail "a right-click on the header shows nothing"
wlrctl pointer move 40 40; sleep .3; wlrctl pointer click left; sleep 1.5  # Maximera, its second row.
grim "$HOME/maximerat.png"
wtype -M logo -k Down -m logo; sleep 1
# A menu beside another one: right-click beside the files, then Sortera.
wlrctl pointer move -5000 -5000; wlrctl pointer move 900 600; sleep .3
wlrctl pointer click right; sleep 1
wlrctl pointer move 40 -50; sleep .3; wlrctl pointer click left; sleep 1
grim "$HOME/sortera.png"
# GTK's key bindings miss the last key wtype is asked for, so there is always one more.
wtype -k Shift_L -s 200 -k Escape -s 200 -k Escape -k Shift_R; sleep .5
# The same from the keyboard alone: the menu, up to Sortera, in to its own menu, and up to Omvänd ordning.
wlrctl pointer move -5000 -5000; sleep .3
wtype -k Shift_L -s 300 -k Menu -s 500 -k Up -s 150 -k Up -s 600 -k Return -s 400 -k Up -s 150 -k Return -k Shift_R
sleep 1
grim "$HOME/tangenter.png"
grep -q '"sort_reverse": true' "$HOME/.config/klart/preferences.json" || fail "Sortera is not reached from the keyboard"
echo "PASS the window's menu, and Sortera with the mouse and the keyboard, on Wayfire"
# Another program's see-through window: not KLART's, so nothing is blurred behind it.
cat > "$HOME/annat.py" <<'PY'
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
window = Gtk.Window(title="Annat")
window.set_visual(window.get_screen().get_rgba_visual())
window.set_app_paintable(True)
window.connect("draw", lambda _w, cr: (cr.set_operator(1), cr.set_source_rgba(1, 1, 1, .5), cr.paint()) and False)
window.set_default_size(600, 300)
window.show_all()
Gtk.main()
PY
python3 "$HOME/annat.py" &
wait_for 10 "the other window did not open" sh -c 'wlrctl toplevel list | grep -q Annat'
sleep 2
grim "$HOME/annat.png"
# The first start's one button, by the keyboard alone: Enter opens Sök, and the first letter lands in it.
klart welcome
wait_for 10 "the first start did not open" sh -c 'wlrctl toplevel list | grep -q "Välkommen till KLART"'
sleep 1
grim "$HOME/forsta.png"
wtype -k Shift_L -s 300 -k Return -s 700 papperskorg -s 400 -k Shift_R; sleep .5
grim "$HOME/forsta-sok.png"
wlrctl toplevel list | grep -q "Välkommen till KLART" && fail "the first start is still there"
wtype -k Shift_L -s 200 -k Return -s 200 -k Shift_R
wait_for 5 "what was typed after Öppna Sök did not reach Sök" sh -c 'wlrctl toplevel list | grep -q Papperskorg'
echo "PASS Öppna Sök gives Sök the keyboard on Wayfire, from the first letter"
# Out again, with a menu still open.
wlrctl pointer move -5000 -5000; wlrctl pointer move 900 600; sleep .3
wlrctl pointer click right; sleep 1
grim "$HOME/meny-kvar.png"
log_out
wait_for 10 "the session does not end with a menu open" ended
echo "PASS logging in again works, and out with a menu open"
