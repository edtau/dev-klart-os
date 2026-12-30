"""What KLART keeps in memory: not the picture once it is on the screen, no closed window, and no
network code on a desktop that has asked for nothing. Run only in gui.yml's headless Labwc
(tests/gui.sh); the screen changes size here."""
import collections
import gc
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
from gi.repository import Gio, GLib  # noqa: F401
FROM_GI = set(sys.modules)  # PyGObject in Debian 13 loads asyncio, and that loads ssl. Not KLART's to choose.
import ui
from ui import Gtk, HOME

assert HOME == Path("/home/klart") and ui.os.getuid() != 0 and ui.os.environ.get("WLR_BACKENDS") == "headless"
app = ui.Session()
app.set_application_id("se.klart.MemoryProbe")
assert app.register() and not app.get_is_remote()
app.hold()
# Not in HOME: the first page is written in this language, and the language probes come after.
NOTES = Path(tempfile.mkdtemp()) / "Anteckningar"
OUTPUT = subprocess.run(["wlr-randr"], capture_output=True, text=True, check=True).stdout.split()[0]


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.005)


def memory(kind):
    for line in Path("/proc/self/smaps_rollup").read_text().splitlines():
        if line.startswith(kind + ":"):
            return int(line.split()[1]) / 1024
    raise AssertionError("no " + kind)


def anonymous():
    """The process's own memory in MiB: not files, nor the buffers it shares with the compositor."""
    return memory("Pss_Anon")


failed = []


def check(right, said):
    print("PASS" if right else "FAIL", said, flush=True)
    if not right:
        failed.append(said)


# The background on a large screen. The picture alone is 11 MiB there, 42 on 4K at 150 %.
subprocess.run(["wlr-randr", "--output", OUTPUT, "--custom-mode", "2560x1440"], check=True)
pump(.5)
before = anonymous()
app.set_background()
assert app.backdrop, "no layer-shell"
pump(1)
kept = anonymous() - before
check(kept < 8, f"the background is on the screen and keeps {kept:.0f} MiB")
app.backdrop.load()  # A change in Inställningar: the picture is read again, and let go again.
pump(1)
kept = anonymous() - before
check(kept < 8, f"a new background keeps {kept:.0f} MiB")

# The health check that runs a minute after login, and Utforskaren: neither talks to anything.
import health  # noqa: E402
health.findings(health.collect())
app.window("files")
pump(.5)
app.last.destroy()
network = sorted({"ssl", "http.client", "urllib.request"} & set(sys.modules) - FROM_GI)
check(not network, f"no network code for Datorns hälsa and Utforskaren: {network}")
before = memory("Pss")
import urllib.request  # noqa: E402,F401
print(f"METRIC the network code would be {memory('Pss') - before:.1f} MiB more", flush=True)

# Inställningar: built once when it opens, and again when one comes back to its tab.
import settingspage  # noqa: E402
built = []
build = settingspage.Settings.build
settingspage.Settings.build = lambda self, title: (built.append(title), build(self, title))[1]
win = app.window("settings")
pump(.3)
check(built == ["Skrivbord"], f"Inställningar is built once when it opens: {built}")
page = win.current()
win.page("files", HOME, new_tab=True)
pump(.2)
built.clear()
win.tabs.set_current_page(win.tabs.page_num(page))
pump(.2)
check(built == ["Skrivbord"], f"and again when its tab comes to the front: {built}")
settingspage.Settings.build = build
win.destroy()
del page

# Every kind of window, opened and closed: nothing of it stays.
import aiwindow  # noqa: E402
import notesapp  # noqa: E402


def explorer_with(kind):
    return lambda: app.window(kind)


OURS = {"explorer", "folder", "settingspage", "programspage", "trashpage", "keyspage", "notesapp", "aiwindow", "widgets"}


def living():
    gc.collect()
    return collections.Counter(type(thing).__name__ for thing in gc.get_objects() if type(thing).__module__ in OURS)


for name, make in (("Utforskaren", explorer_with("files")), ("Inställningar", explorer_with("settings")),
                   ("Program", explorer_with("apps")), ("Papperskorg", explorer_with("trash")),
                   ("Kortkommandon", explorer_with("keys")),
                   ("Anteckningar", lambda: notesapp.show(app, NOTES, [])), ("AI", lambda: aiwindow.show(app, []))):
    start = living()
    for _ in range(4):
        win = make()
        pump(.25)
        win.destroy()
        pump(.1)
    win = None
    pump(.4)
    left = {kind: count for kind, count in (living() - start).items() if count > 0}
    check(not left, f"{name}: four windows opened and closed, left {left}")

assert not failed, f"{len(failed)} failed: {failed}"
