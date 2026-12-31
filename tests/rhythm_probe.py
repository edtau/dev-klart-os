"""Calm to look at (docs/DESIGN.md, KLART LUGNT), measured on the real windows: every row in
Inställningar as high as the next and from the same edge, Hem's folders in one set of columns, no name
twice in the header and the tab under it, and no empty foot under an empty trash."""
import gc
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../desktop"))
import ui  # noqa: E402
from gi.repository import Gtk  # noqa: E402
import design  # noqa: E402
import settingspage  # noqa: E402
from widgets import HOME  # noqa: E402


def turn(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(0.01)


def walk(widget):
    yield widget
    if isinstance(widget, Gtk.Container):
        found = []
        widget.forall(found.append)
        for child in found:
            yield from walk(child)


def page_of(name):
    return [page for page in gc.get_objects() if type(page).__name__ == name and page.get_mapped()][-1]


def left(widget, page):
    return widget.translate_coordinates(page, 0, 0)[0]


def settings(page):
    heights, edges, rows = set(), set(), 0
    for section in settingspage.SECTIONS:
        page.select(section)
        turn(0.5)
        for child in page.content.get_children():
            style = child.get_style_context()
            if child.get_mapped() and (style.has_class("setting") or style.has_class("link-row")):
                text = next(w for w in walk(child) if isinstance(w, Gtk.Label))
                heights.add(child.get_allocated_height())
                edges.add(left(text, page.content))
                rows += 1
    assert rows > 20, rows
    assert heights == {design.TARGET + 8}, f"rows of different heights: {sorted(heights)}"
    assert len(edges) == 1, f"rows from different edges: {sorted(edges)}"
    print(f"PASS Inställningar: {rows} rows, all {heights.pop()} px and from the same edge")


def columns(page):
    def lefts(view, count):
        out = []
        for index in range(count):
            _found, area = view.get_cell_rect(Gtk.TreePath.new_from_indices([index]), None)
            out.append(view.translate_coordinates(page, area.x, area.y)[0])
        return sorted(set(out))
    system, own = lefts(page.system, len(page.tiles)), lefts(page.grid, len(page.store))
    shared = min(len(system), len(own))
    assert shared >= 2, (system, own)
    assert system[:shared] == own[:shared], f"two sets of columns on Hem: {system} and {own}"
    title = left(page.system_title, page) + page.system_title.get_style_context().get_margin(Gtk.StateFlags.NORMAL).left
    assert system[0] == title, f"the folders start at {system[0]}, their heading at {title}"
    print("PASS Hem: one set of columns, from the same edge as its headings")


def main():
    for name in ("Dokument", "Bilder", "Musik", "Skisser", "Recept", "Resor"):
        (HOME / name).mkdir(exist_ok=True)
    app = ui.Session()
    app.register(None)
    ui.use_style()
    app.open_view(["files"])
    turn(1)
    window = app.get_windows()[0]
    columns(page_of("Folder"))

    def names():
        return [w.get_text() for w in walk(window.header) if isinstance(w, Gtk.Label) and w.get_mapped() and w.get_text()]
    assert any("Hem" in name for name in names()), names()
    app.open_view(["settings"])
    turn(1)
    settings(page_of("Settings"))
    high = window.klart_header.bar.get_allocated_height()
    for mode, title in (("settings", "Inställningar"), ("keys", "Kortkommandon"), ("trash", "Papperskorg")):
        app.open_view([mode])
        turn(0.6)
        assert window.klart_header.bar.get_allocated_height() == high == design.HEADER, \
            f"the header is {window.klart_header.bar.get_allocated_height()} px with {title}, else {high}: the page jumps"
        assert names().count(title) == 1, f"{title} stands {names().count(title)} times in the header with its tabs: {names()}"
    trash = page_of("TrashPage")
    trash.loaded([])
    turn(0.3)
    assert not trash.status.get_mapped(), "an empty foot under an empty trash"
    print("PASS each name once, and no empty foot")
    if os.path.isdir("evidence"):
        subprocess.run(["grim", "evidence/lugnt.png"], check=False)


main()
