#!/bin/bash
set -eu
test "$HOME" = /home/klart && test "$(id -u)" != 0 && test "$WLR_BACKENDS" = headless || exit 1
cd "$KLART_SOURCE"
trap 'cat evidence/session.log 2>/dev/null || true; labwc --exit' EXIT
mkdir -p "$HOME"/{Dokument,Bilder,Projekt,Hämtningar} "$HOME/.config"
printf 'XDG_DOCUMENTS_DIR="$HOME/Dokument"\nXDG_PICTURES_DIR="$HOME/Bilder"\nXDG_DOWNLOAD_DIR="$HOME/Hämtningar"\n' > "$HOME/.config/user-dirs.dirs"
echo 'KLART' > "$HOME/Läs mig.txt"
function photo() { sleep 1; grim "evidence/$1.png"; }
function state() { python3 -B tests/window_state.py "$1" "$2"; }
# Every option KLART gives fuzzel and swaylock must exist in Debian's versions.
python3 - <<'PY'
import subprocess, sys
sys.path.insert(0, "desktop")
import palette
for program, args in (("fuzzel", palette.fuzzel_args(True, "Sök", "x")), ("swaylock", palette.swaylock_args())):
    shown = subprocess.run([program, "--help"], capture_output=True, text=True)
    text = shown.stdout + shown.stderr
    missing = [a for a in args if a.startswith("--") and a not in text]
    assert not missing, (program, missing)
print("PASS fuzzel and swaylock know every option in palette.py")
PY
swaybg -i "$KLART_SOURCE/desktop/gryning.png" -m fill &
backdrop=$!
python3 -B tests/gui_bench.py previous 0.3
python3 -B tests/gui_bench.py . 0.5
python3 -B tests/search_bench.py
python3 -B tests/gui_probe.py > evidence/probe.log 2>&1 || { cat evidence/probe.log; exit 1; }
cat evidence/probe.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/probe.log; then exit 1; fi
# A window that has been moved stays where it is when the theme, the language or anything else changes.
python3 -B tests/stay_probe.py > evidence/stay.log 2>&1 || { cat evidence/stay.log; exit 1; }
grep '^PASS' evidence/stay.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/stay.log; then exit 1; fi
# A 32" screen, a 24" one and a laptop's: a maximised window is a sheet on the large ones.
python3 -B tests/big_screen_probe.py > evidence/big.log 2>&1 || { cat evidence/big.log; exit 1; }
grep '^PASS' evidence/big.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/big.log; then exit 1; fi
# What stays in memory: not the background's picture, and no closed window.
python3 -B tests/memory_probe.py > evidence/memory.log 2>&1 || { cat evidence/memory.log; exit 1; }
grep '^PASS' evidence/memory.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/memory.log; then exit 1; fi
# Large folders: the window does not stand still, and photos do not stay in memory.
python3 -B tests/folder_probe.py > evidence/folder.log 2>&1 || { cat evidence/folder.log; exit 1; }
grep -E '^(PASS|METRIC)' evidence/folder.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/folder.log; then exit 1; fi
# The right-click menus from the keyboard, and that none of them stays in memory.
python3 -B tests/menu_probe.py > evidence/menu.log 2>&1 || { cat evidence/menu.log; exit 1; }
grep '^PASS' evidence/menu.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/menu.log; then exit 1; fi
# Alt + Tab closes windows: one with × or Delete, all with Stäng alla, and one that asks something stays.
python3 -B tests/close_probe.py > evidence/close.log 2>&1 || { cat evidence/close.log; exit 1; }
grep '^PASS' evidence/close.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/close.log; then exit 1; fi
# Program: everything on the computer in view at once, on a small screen and a big one.
python3 -B tests/program_probe.py > evidence/program.log 2>&1 || { cat evidence/program.log; exit 1; }
grep '^PASS' evidence/program.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/program.log; then exit 1; fi
# Sök: the panel, its answers, its keys and what they open, and fuzzel in reserve.
python3 -B tests/sok_probe.py > evidence/sok.log 2>&1 || { cat evidence/sok.log; exit 1; }
grep -E '^(PASS|METRIC)' evidence/sok.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/sok.log; then exit 1; fi
# KLART's own password window, with polkit and PAM.
python3 -B tests/auth_probe.py > evidence/auth.log 2>&1 || { cat evidence/auth.log; exit 1; }
grep '^PASS' evidence/auth.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/auth.log; then exit 1; fi
# Locked before the computer sleeps, dark and locked when nobody is there, with the real swaylock.
python3 -B tests/rest_probe.py > evidence/rest.log 2>&1 || { cat evidence/rest.log; exit 1; }
grep '^PASS' evidence/rest.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/rest.log; then exit 1; fi
# Skärmklipp: a rectangle pulled with a mouse, pasted by another program and saved.
python3 -B tests/clip_probe.py > evidence/klipp.log 2>&1 || { cat evidence/klipp.log; exit 1; }
grep -E '^(PASS|METRIC)' evidence/klipp.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/klipp.log; then exit 1; fi
# The battery's words: once, without taking the keyboard, away with a click or the charger.
python3 -B tests/battery_probe.py > evidence/battery.log 2>&1 || { cat evidence/battery.log; exit 1; }
grep '^PASS' evidence/battery.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/battery.log; then exit 1; fi
# The volume key, from KLART's own key binding to the bar and away again.
python3 -B tests/level_probe.py > evidence/level.log 2>&1 || { cat evidence/level.log; exit 1; }
grep '^PASS' evidence/level.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/level.log; then exit 1; fi
# Tabs stand in the header: no row of their own, in view, moved and closed.
python3 -B tests/tabs_probe.py > evidence/tabs.log 2>&1 || { cat evidence/tabs.log; exit 1; }
cat evidence/tabs.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/tabs.log; then exit 1; fi
# Pictures and music: described, seen while they grow, stopped, kept, and made though the window is closed.
python3 -B tests/make_probe.py > evidence/gora.log 2>&1 || { cat evidence/gora.log; exit 1; }
grep '^PASS' evidence/gora.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/gora.log; then exit 1; fi
# A whole book: opened, read, paused, its suggestions answered from the keyboard, and the copy saved.
python3 -B tests/book_probe.py > evidence/bok.log 2>&1 || { cat evidence/bok.log; exit 1; }
grep '^PASS' evidence/bok.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/bok.log; then exit 1; fi
# The model store: fetched several at once, stopped, removed, chosen. With an Ollama made for the test.
python3 -B tests/models_probe.py > evidence/models.log 2>&1 || { cat evidence/models.log; exit 1; }
grep '^PASS' evidence/models.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/models.log; then exit 1; fi
# Calm to look at: rows of one height, one set of columns, each name once.
python3 -B tests/rhythm_probe.py > evidence/rhythm.log 2>&1 || { cat evidence/rhythm.log; exit 1; }
grep '^PASS' evidence/rhythm.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/rhythm.log; then exit 1; fi
# Anteckningar: saved in every language, formatted right after every edit, lists that stay.
python3 -B tests/notes_probe.py > evidence/notes.log 2>&1 || { cat evidence/notes.log; exit 1; }
grep '^PASS' evidence/notes.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/notes.log; then exit 1; fi
# An AI answer is followed from its end only.
python3 -B tests/ai_probe.py > evidence/ai.log 2>&1 || { cat evidence/ai.log; exit 1; }
grep '^PASS' evidence/ai.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/ai.log; then exit 1; fi
python3 -B tests/gui_scratch.py
python3 -B tests/terminal_probe.py > evidence/terminal.log 2>&1 || { cat evidence/terminal.log; exit 1; }
cat evidence/terminal.log
# KLART Flow: the store's own kit, its window light, dark and narrow, playback without a sound card.
python3 -B tests/flow_probe.py > evidence/flow.log 2>&1 || { cat evidence/flow.log; exit 1; }
cat evidence/flow.log
if grep -E 'Traceback|CRITICAL|Error:' evidence/flow.log; then exit 1; fi
# Every window in English and in Swedish: no text in the other language.
# Every language file (docs/SPRAK.md) as well as Swedish.
for code in $(python3 -B -c 'import sys; sys.path.insert(0, "desktop"); import lang; print(*lang.CODES)'); do
    # As klart-session starts it: a Swedish system, and LANGUAGE for the language.
    language=$(python3 -B -c "import sys; sys.path.insert(0, 'desktop'); import lang; print(lang.info('$code')['#gettext'])")
    LANG=sv_SE.UTF-8 LANGUAGE="$language" python3 -B tests/lang_probe.py "$code" > "evidence/lang-$code.log" 2>&1 || { cat "evidence/lang-$code.log"; exit 1; }
    cat "evidence/lang-$code.log"
done
kill "$backdrop"
mkdir -p "$HOME"/Dokument/{Ekonomi,Manus,Resor} "$HOME"/Projekt/{Design,Källkod,Tester}
echo 'KLART OS' > "$HOME/Projekt/Planering.txt"
mkdir -p "$HOME/.config/klart" && echo '{"appearance": "light"}' > "$HOME/.config/klart/preferences.json"  # Same photos day and night.
# A dark foot.ini of the person's own (no KLART line): the window pictures below compare a dark
# terminal against the light explorer, and KLART leaves a foot.ini of your own alone.
mkdir -p "$HOME/.config/foot" && sed 1d desktop/foot.ini > "$HOME/.config/foot/foot.ini"
# Under klart-vakt, as the session starts it (etc/xdg/labwc/autostart). No first-start sheet over the tests.
(cd "$HOME" && KLART_WELCOME=0 exec klart-vakt) >evidence/session.log 2>&1 &
sleep 1
klart files
photo files
wtype -M ctrl -k t -m ctrl
sleep .3
klart settings
photo settings
wtype -M alt -k F4 -m alt
sleep .4
# Windows keep their own size. Alt + Tab and Super + number go through KLART's switcher.
klart files
sleep 2
photo ensam
state se.klart.Workspace shown
klart terminal &
sleep 3
photo fokus
state se.klart.Workspace shown
state foot active
# A quick Alt + Tab, through Labwc's key binding: straight back to the previous window.
wtype -M alt -k Tab -m alt
sleep 2
photo tillbaka
state se.klart.Workspace active
state foot shown
# Super + 2 is the terminal, the second window opened.
wtype -M logo -k 2 -m logo
sleep 1.5
state foot active
wtype -M logo -k 1 -m logo
sleep 1.5
state se.klart.Workspace active
# Alt held: the switcher stays open with pictures until Alt is released.
photo innan
wtype -M alt -k Tab -s 1500 -m alt &
held=$!
sleep .2
grim evidence/vaxlare.png
wait "$held"  # Only wtype: a bare wait would also wait for the terminal.
sleep 1.5
state foot active
python3 - <<'PY'
from PIL import Image, ImageChops
def frame(name):
    return Image.open("evidence/"+name+".png").convert("RGB")
def diff(a, b, box=None):
    first, second = frame(a), frame(b)
    if box:
        first, second = first.crop(box), second.crop(box)
    pixels = ImageChops.difference(first, second).convert("L")
    return sum(pixels.histogram()[12:])/(pixels.width*pixels.height)
assert diff("files","settings") > .04, f"Inställningar did not come within a second: {diff('files', 'settings'):.3f}"
assert diff("ensam","fokus") > .03, "the terminal did not open"
assert diff("fokus","tillbaka") > .03, "Alt+Tab did not bring back the explorer"
# The switcher sits in the middle of the screen while Alt is held.
width, height = frame("innan").size
middle = (width // 4, height // 3, 3 * width // 4, 2 * height // 3)
assert diff("innan", "vaxlare", middle) > .2, "no switcher while Alt is held"
print("PASS windows keep their size, quick Alt + Tab and Super + 1 and 2")
PY
# As the VM does it: a new tab, Ctrl + L, "..", Enter. Utforskaren must still be there.
wtype -M logo -k 1 -m logo
sleep 1
state se.klart.Workspace active
wtype -M logo -k f -m logo  # Full screen, as in the VM.
sleep .6
wtype -M ctrl -k t -m ctrl
sleep .6
wtype -M ctrl -k l -m ctrl
sleep .3
wtype -- ..
wtype -k Return
sleep 2
state se.klart.Workspace shown
wtype -M ctrl -k Tab -m ctrl
sleep .5
wtype -M ctrl -M shift -k Tab -m shift -m ctrl
sleep .5
state se.klart.Workspace shown
echo "PASS new tab, Ctrl + L, .., Enter and Ctrl + Tab with real keys"
if grep -E 'Traceback|CRITICAL|Error:|Segmentation|Fatal' evidence/session.log; then exit 1; fi
# Kom igång: the sheet from the running desktop, one at a time, seen only once it is closed.
rm -f "$HOME/.config/klart/valkommen"  # The language probes showed the sheet before.
klart welcome; klart welcome
sleep 2
test "$(wlrctl toplevel list | grep -c "Välkommen till KLART")" = 1 || { wlrctl toplevel list; echo "FAIL Kom igång"; exit 1; }
test ! -e "$HOME/.config/klart/valkommen" || { echo "FAIL the sheet counted as seen while open"; exit 1; }
wlrctl toplevel close "title:Välkommen till KLART"
for _ in $(seq 1 20); do test -e "$HOME/.config/klart/valkommen" && break; sleep .25; done
test -e "$HOME/.config/klart/valkommen" || { echo "FAIL the sheet not seen after closing"; exit 1; }
echo "PASS Kom igång opens once and counts as seen when closed"
# klart-vakt: the desktop's process stopped by an error (SIGSEGV) comes back by itself within
# seconds, with Anteckningar open again on its page. Last: the crash writes to the log above.
klart notes
sleep 3
wlrctl toplevel list | grep -q "Anteckningar" || { wlrctl toplevel list; echo "FAIL Anteckningar did not open"; exit 1; }
before=$(pgrep -f "ui.py desktop" | head -1)
kill -SEGV "$before"
for _ in $(seq 1 60); do
    now=$(pgrep -f "ui.py desktop" | head -1)
    if [ -n "$now" ] && [ "$now" != "$before" ] && busctl --user call se.klart.Workspace /se/klart/Workspace \
            org.gtk.Actions List >/dev/null 2>&1; then break; fi
    sleep .25
done
[ -n "$now" ] && [ "$now" != "$before" ] || { echo "FAIL the desktop was not started again"; exit 1; }
for _ in $(seq 1 24); do wlrctl toplevel list | grep -q "Anteckningar" && break; sleep .25; done
wlrctl toplevel list | grep -q "Anteckningar" || { wlrctl toplevel list; echo "FAIL Anteckningar did not open again"; exit 1; }
grep -q "KLART startar om det" "$HOME/.local/state/klart/session.log"
grep -q " 139$" "$HOME/.local/state/klart/omstarter"
echo "PASS klart-vakt: the desktop back after SIGSEGV, Anteckningar open again"
# Isolation that learns: Anteckningar was open in the desktop when it stopped, so it came back as a
# program of its own, and opens so until KLART is updated.
pgrep -f "notesapp.py" >/dev/null || { echo "FAIL Anteckningar not a program of its own after the error"; exit 1; }
test -s "$HOME/.local/state/klart/egna-fonster" || { echo "FAIL the desktop did not learn to keep them apart"; exit 1; }
echo "PASS Anteckningar a program of its own after the error"
touch evidence/done
