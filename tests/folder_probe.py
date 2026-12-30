"""Large folders in Utforskaren: how long the window stands still, and what the photos leave in
memory. Run only in gui.yml's headless Labwc (tests/gui.sh)."""
import ctypes
import gc
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import ui
from ui import Gtk, GdkPixbuf, HOME
import design
import icons

assert HOME == Path("/home/klart") and ui.os.getuid() != 0 and ui.os.environ.get("WLR_BACKENDS") == "headless"
app = ui.Session()
app.set_application_id("se.klart.FolderProbe")
assert app.register() and not app.get_is_remote()
app.hold()
ROOT = Path(tempfile.mkdtemp())  # Not in HOME, which the steps after this one take pictures of.


def pump(done, seconds):
    """Run until done() and half a second more. The longest single stop, in ms."""
    longest, end = 0, time.monotonic() + seconds
    while time.monotonic() < end:
        start = time.perf_counter()
        busy = Gtk.events_pending()
        if busy:
            Gtk.main_iteration_do(False)
        longest = max(longest, time.perf_counter() - start)
        if not busy:
            time.sleep(.002)
        if done():
            end, done = min(end, time.monotonic() + .5), lambda: False
    return longest * 1000


def anonymous():
    gc.collect()
    ctypes.CDLL(None).malloc_trim(0)
    for line in Path("/proc/self/smaps_rollup").read_text().splitlines():
        if line.startswith("Pss_Anon:"):
            return int(line.split()[1]) / 1024
    raise AssertionError("no Pss_Anon")


def places(view, count):
    return [(r.x, r.y, r.width, r.height) for r in
            (view.get_cell_rect(Gtk.TreePath.new_from_indices([n]), None)[1] for n in range(count))]


# 3 000 files. Measured against GTK's own IconView with the same rows, on the same computer.
FILES = 3000
many, empty = ROOT / "Många", ROOT / "Tom"
many.mkdir()
empty.mkdir()
for n in range(FILES):
    (many / f"fil {'med ett längre namn ' * (n % 3)}{n:05}.txt").touch()
win = app.window("files", empty)
folder = win.current()
pump(lambda: folder.history.path == empty and not folder.navigating, 5)
folder.load(many)
stop = pump(lambda: len(folder.grid.get_model() or ()) == FILES, 30)
assert len(folder.store) == FILES
ours = places(folder.grid, FILES)

plain = Gtk.IconView(pixbuf_column=6, item_width=design.CELL, item_padding=6, row_spacing=6, column_spacing=6,
                     margin=12, margin_start=design.CONTENT - 6, margin_end=design.CONTENT - 6)
words = folder.words
name = Gtk.CellRendererText(ellipsize=words.get_property("ellipsize"), alignment=words.get_property("alignment"),
                            xalign=.5, wrap_mode=words.get_property("wrap-mode"), wrap_width=design.CELL)
plain.pack_end(name, False)
plain.add_attribute(name, "text", 7)
plain.add_attribute(name, "weight", 1)
plain.get_style_context().add_class("files")
other = Gtk.Window()
other.set_default_size(700, 500)
scrolled = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
scrolled.add(plain)
other.add(scrolled)
other.show_all()
pump(lambda: True, 2)
plain.set_model(folder.store)
theirs = pump(lambda: True, 30)
print(f"METRIC {FILES} files: the window stands still {stop:.0f} ms, GTK's own grid {theirs:.0f} ms", flush=True)
assert stop < theirs * .75, "the grid measures every name again and again"
sizes = {(w, h) for _x, _y, w, h in ours}
assert {w for w, _h in sizes} == {w for _x, _y, w, _h in places(plain, FILES)}, "other cells than GTK's own"
assert folder.grid.get_preferred_width()[0] < 200, "the grid holds the window open"
other.destroy()
plain = other = scrolled = name = None  # It shares the folder's rows, and would keep its photos.
print("PASS a folder with many files", flush=True)

# Photos: seven folders of 80, each photo its own.
first = ROOT / "foto.jpg"
picture = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ui.HERE / "bakgrunder/sjo-dag.webp"), 1200, 800, False)
picture.savev(str(first), "jpeg", ["quality"], ["80"])
del picture
folders = [ROOT / f"Resa {n}" for n in range(7)]
for n, path in enumerate(folders):
    path.mkdir()
    for k in range(80):
        shutil.copy(first, path / f"bild {n}-{k:02}.jpg")
folder.load(empty)
pump(lambda: folder.history.path == empty and not folder.navigating, 5)
before = anonymous()


def photos():
    return sum(1 for row in folder.listing if row[6].get_width() == icons.PREVIEW_W)


for path in folders:
    folder.load(path)
    pump(lambda: folder.history.path == path and photos() == 80, 20)
    assert photos() == 80, f"{photos()} of 80 photos in {path.name}"
    assert all(row[7] == Path(row[4]).stem for row in folder.listing), "a photo is named without its extension"
kept = anonymous() - before
assert len(folder.previews) == icons.PREVIEWS_PER_FOLDER, len(folder.previews)
print(f"METRIC 560 photos seen, {len(folder.previews)} kept: {kept:.0f} MiB", flush=True)
assert kept < 40, "thumbnails take more than their pixels"
folder.load(folders[0])  # The first folder's were let go: they are read again.
pump(lambda: folder.history.path == folders[0] and photos() == 80, 20)
assert photos() == 80
print("PASS photos: the ones last seen are kept, the others read again", flush=True)
win.destroy()
folder = win = words = None
pump(lambda: True, 2)
left = anonymous() - before
print(f"METRIC the window closed: {left:.0f} MiB left of the photos", flush=True)
assert left < 8, "memory from the photos stays when the window is closed"
print("PASS a closed window gives the photos' memory back", flush=True)
shutil.rmtree(ROOT)
