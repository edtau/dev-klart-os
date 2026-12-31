"""What KLART keeps in memory: not the picture once it is on the screen, and no closed window. Run
only in gui.yml's headless Labwc (tests/gui.sh); the screen changes size here."""
import collections
import gc
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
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


def anonymous():
    """The process's own memory in MiB: not files, nor the buffers it shares with the compositor."""
    for line in Path("/proc/self/smaps_rollup").read_text().splitlines():
        if line.startswith("Pss_Anon:"):
            return int(line.split()[1]) / 1024
    raise AssertionError("no Pss_Anon")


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

# A picture of the person's own: read for its colours by the first program, and only once.
import widgets  # noqa: E402
own = Path(tempfile.mkdtemp()) / "eget.jpg"
ui.GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ui.HERE / "bakgrunder/skog-natt.webp"), 800, 450, False).savev(str(own), "jpeg", [], [])
read, decode = [], widgets.decoded_colours
widgets.decoded_colours = lambda path: (read.append(path), decode(path))[1]
with_own = {"pack": "", "flat": False, "tint": True, "wallpaper": str(own)}
usual = {key: ui.P[key] for key in with_own}
ui.P.update(with_own)
widgets.style()
seen = widgets.wallpaper_tint(), widgets.wallpaper_extremes()
check(len(read) == 1 and widgets.TINT_FILE.read_text() == seen[0], f"an own picture is read once for its colours: {len(read)}")
widgets._COLOURS.clear()  # As in the next program that starts.
check((widgets.wallpaper_tint(), widgets.wallpaper_extremes()) == seen and len(read) == 1, "and not again by the next program")
ui.os.utime(own, ns=(1, 1))
widgets.wallpaper_tint()
check(len(read) == 2, "but again when the file is another")
ui.P["tint"] = False
check(widgets.wallpaper_tint() is None and not widgets.TINT_FILE.exists(), "no hint of a colour for Sök when it is off")
widgets.decoded_colours = decode
ui.P.update(usual)
widgets.style()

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


OURS = {"explorer", "folder", "settingspage", "programspage", "trashpage", "keyspage", "notesapp", "aiwindow", "widgets",
        "tabstrip", "modelspage"}


def living():
    gc.collect()
    return collections.Counter(type(thing).__name__ for thing in gc.get_objects() if type(thing).__module__ in OURS)


for name, make in (("Utforskaren", explorer_with("files")), ("Inställningar", explorer_with("settings")),
                   ("Program", explorer_with("apps")), ("Papperskorg", explorer_with("trash")),
                   ("Kortkommandon", explorer_with("keys")), ("AI-modeller", explorer_with("models")),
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

# The steps after this one in gui.sh compare pictures taken on the small screen.
subprocess.run(["wlr-randr", "--output", OUTPUT, "--custom-mode", "1280x720"], check=True)
pump(.5)
assert not failed, f"{len(failed)} failed: {failed}"
