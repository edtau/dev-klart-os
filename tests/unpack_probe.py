"""Packa upp in Utforskaren: from the menu and with Enter, taken back with Ctrl + Z, and an archive that
needs a program from the store. Run only in gui.yml's headless Labwc (tests/gui.sh)."""
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ui
from ui import Gtk, Gio, GLib, HOME
import archives
import folder as folders
import subprocess

assert HOME == Path("/home/klart") and ui.os.getuid() != 0 and ui.os.environ.get("WLR_BACKENDS") == "headless"
app = ui.Session()
app.set_application_id("se.klart.UnpackProbe")
assert app.register() and not app.get_is_remote()
app.hold()
DESK = Path(tempfile.mkdtemp(dir=HOME)) / "Hämtat"
DESK.mkdir()
with zipfile.ZipFile(DESK / "Semester.zip", "w") as archive:
    for name in ("karta.txt", "packlista.txt", "bilder/hamnen.txt"):
        archive.writestr(name, "x")
(DESK / "Bok.rar").write_bytes(b"Rar!")


def wait(done, what, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if done():
            return
        time.sleep(.01)
    raise AssertionError(what)


def settle(seconds=.5):
    end = time.monotonic() + seconds
    wait(lambda: time.monotonic() > end, "settle", seconds + 1)


def shot(name):
    settle()
    subprocess.run(["grim", f"evidence/{name}.png"], check=True)


win = app.window("files", DESK)
page = win.current()
shown = lambda: sorted(row[4] for row in page.store)
wait(lambda: shown() == ["Bok.rar", "Semester.zip"], "the folder")

actions = dict(page.item_actions([DESK / "Semester.zip"])[:4])
assert "Packa upp" in actions, actions
assert "Packa upp" not in [title for title, _do in page.item_actions([DESK])]
actions["Packa upp"]()
wait(lambda: "Semester" in shown() and page.selection() == (DESK / "Semester",), "unpacked and marked")
assert sorted(p.name for p in (DESK / "Semester").iterdir()) == ["bilder", "karta.txt", "packlista.txt"]
assert (DESK / "Semester.zip").exists()
shot("packa-upp")
with patch.object(Gio.File, "trash", lambda self, _c: archives.shutil.rmtree(self.get_path())):  # /tmp has no Papperskorg.
    page.undo()
    wait(lambda: not (DESK / "Semester").exists() and not app.transferring, "taken back")

# Enter, on a computer where nothing opens a zip.
with patch.object(Gio.File, "query_default_handler", side_effect=GLib.Error("none")):
    page.open_path("Semester.zip")
wait(lambda: (DESK / "Semester/karta.txt").exists() and not app.transferring, "Enter unpacks")

asked = []
with patch.object(archives, "reader", return_value=None), \
        patch.object(folders, "message", lambda _win, text, ask=False: asked.append((text, ask)) or True):
    page.unpack(DESK / "Bok.rar")
    wait(lambda: asked and not app.transferring, "the store is offered")
assert "Xarchiver" in asked[0][0] and asked[0][1], asked
store = win.current()
wait(lambda: [row for row in store.visible_rows() if row.entry.name == "Xarchiver"], "Xarchiver in Program")
shot("packa-upp-program")
assert not [name for name in ui.os.listdir(DESK) if name.startswith(".klart-")]
print("PASS Packa upp from the menu and with Enter, Ctrl + Z, and the way to Xarchiver")
