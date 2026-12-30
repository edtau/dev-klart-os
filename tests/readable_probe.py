"""Every word in every KLART window, in every colour theme, light and dark: can it be read?

    python3 -B tests/readable_probe.py [--report] [--themes c64,amiga] [--pictures FOLDER]

Run only with the ephemeral HOME and headless Wayland display set by gui.yml. test_palette.py
counts on colours; this draws the real windows at three times their size and measures each word
where it stands: its colour against the colour behind it (WCAG 2.2: 4.5:1 for text, 3:1 for
symbols), once at rest and once with the pointer over every button and row. It also finds text cut
off by its own window, which a theme with a wider typeface can cause.
"""
import functools
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

import cairo
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
assert HOME == Path("/home/klart") and os.getuid() != 0 and os.environ.get("WLR_BACKENDS") == "headless"
ARGS = sys.argv[1:]
REPORT = "--report" in ARGS


def option(name):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else None


PREFS = HOME / ".config/klart/preferences.json"
PREFS.parent.mkdir(parents=True, exist_ok=True)
saved = PREFS.read_text() if PREFS.exists() else None
PREFS.write_text(json.dumps({"appearance": "light", "flat": True, "tint": False, "motion": False}))
os.environ["KLART_WELCOME"] = "0"
for name in ("Dokument/Ekonomi", "Dokument/Manus", "Bilder", "Projekt/Design"):
    (HOME / name).mkdir(parents=True, exist_ok=True)
(HOME / "Projekt/Planering.txt").write_text("KLART OS\n")
(HOME / "Projekt/hej.py").write_text("print('hej')\n")
(HOME / "Projekt/Budget 2027.ods").write_text("Budget\n")

sys.path.insert(0, os.environ.get("KLART_DESKTOP", str(ROOT / "desktop")))
import palette  # noqa: E402
import ui  # noqa: E402
from ui import Gtk  # noqa: E402
from gi.repository import Gdk, Gio, Pango  # noqa: E402

SCALE = 3
TEXT, SYMBOL = 4.5, 3.0
app = ui.Session()
app.set_application_id("se.klart.ReadableProbe")
assert app.register() and not app.get_is_remote()
app.hold()
ui.use_style()
# The windows' soft shadows take a second each to draw at this size, and nothing is read in them.
plain = Gtk.CssProvider()
plain.load_from_data(b"window.csd > decoration, window.csd > decoration:backdrop, dialog.csd > decoration, "
                     b"dialog.csd > decoration:backdrop, .sheet { box-shadow: none; }")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), plain, Gtk.STYLE_PROVIDER_PRIORITY_USER)
problems, cut, unseen, words_read, skipped = {}, {}, {}, 0, []


def pump(seconds=.15):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.005)


def walk(widget):
    yield widget
    if isinstance(widget, Gtk.Container):
        children = []
        widget.forall(children.append)
        for child in children:
            yield from walk(child)


@functools.lru_cache(maxsize=200000)
def ratio(colour, back):
    return palette.contrast(colour, back), colour


class Picture:
    """A window drawn large, and the colours in a part of it."""

    def __init__(self, window):
        window.check_resize()  # GTK draws nothing of a window whose places are still to be given out.
        self.window = window
        self.w, self.h = window.get_allocated_width() * SCALE, window.get_allocated_height() * SCALE
        self.surface = cairo.ImageSurface(cairo.FORMAT_RGB24, self.w, self.h)
        cr = cairo.Context(self.surface)
        back = palette._rgb(palette.colors(ui.P["dark"])["paper"])
        cr.set_source_rgb(*(v / 255 for v in back))
        cr.paint()
        cr.scale(SCALE, SCALE)
        window.draw(cr)
        self.surface.flush()
        self.image = Image.frombuffer("RGB", (self.w, self.h), bytes(self.surface.get_data()), "raw", "BGRX",
                                      self.surface.get_stride(), 1)

    def contrast(self, x, y, w, h):
        """(contrast, text colour, colour behind) of what is drawn in a rectangle of the window."""
        x0, x1 = max(0, int(x * SCALE)), min(self.w, int((x + w) * SCALE))
        y0, y1 = max(0, int(y * SCALE)), min(self.h, int((y + h) * SCALE))
        if x1 <= x0 or y1 <= y0:
            return None
        count = {pixel: n for n, pixel in self.image.crop((x0, y0, x1, y1)).getcolors((x1 - x0) * (y1 - y0))}
        back = "#%02x%02x%02x" % max(count, key=count.get)
        floor = max(2, sum(count.values()) // 2000)  # Not one odd pixel.
        best = max((ratio("#%02x%02x%02x" % pixel, back) for pixel, n in count.items() if n >= floor),
                   default=(1, back))
        return best[0], best[1], back


def inside(widget, window, x, y, w, h):
    """The rectangle in the window's coordinates, or None where a scrolled area hides it."""
    at = widget.translate_coordinates(window, int(x), int(y))
    if at is None:
        return None
    box = [at[0], at[1], at[0] + w, at[1] + h]
    parent = widget.get_parent()
    while parent is not None and parent is not window:
        if isinstance(parent, (Gtk.Viewport, Gtk.ScrolledWindow)):
            corner = parent.translate_coordinates(window, 0, 0)
            box = [max(box[0], corner[0]), max(box[1], corner[1]),
                   min(box[2], corner[0] + parent.get_allocated_width()),
                   min(box[3], corner[1] + parent.get_allocated_height())]
        parent = parent.get_parent()
    if box[2] - box[0] < w - 1 or box[3] - box[1] < h - 1:
        return None
    return box[0], box[1], box[2] - box[0], box[3] - box[1]


def pieces(layout, text):
    """(word, x, y, w, h) of each word as the layout places it."""
    raw, at = text.encode(), 0
    for word in text.split():
        start = raw.find(word.encode(), at)
        at = start + len(word.encode())
        a, b = layout.index_to_pos(start), layout.index_to_pos(at)
        x0, x1, y, h = (v / Pango.SCALE for v in (a.x, b.x, a.y, a.height))
        if b.y != a.y or x1 <= x0:  # Broken over a line: its first letters are enough.
            x1 = x0 + max(6, a.width / Pango.SCALE)
        yield word, x0, y, x1 - x0, h


def texts(widget):
    """(text, layout, x, y) for a widget that draws text of its own."""
    if isinstance(widget, Gtk.Label):
        text = widget.get_text()
        if text.strip():
            layout, (x, y) = widget.get_layout(), widget.get_layout_offsets()
            here = widget.get_allocation()
            if widget.get_has_window():
                return text, layout, x, y
            return layout.get_text(), layout, x - here.x, y - here.y
    elif isinstance(widget, Gtk.Entry):
        layout, (x, y) = widget.get_layout(), widget.get_layout_offsets()
        text = layout.get_text()
        if text.strip():
            return text, layout, x, y
    return None


def cells(widget, state):
    """(what, x, y, w, h) of the text a list, a grid of files or a page of text draws by itself."""
    if isinstance(widget, Gtk.TreeView):
        shown = widget.get_visible_range()
        path = shown and shown[0]
        while path is not None and path <= shown[1]:
            for column in widget.get_columns():
                for cell in column.get_cells():
                    if isinstance(cell, Gtk.CellRendererText):
                        column.cell_set_cell_data(widget.get_model(), widget.get_model().get_iter(path), False, False)
                        if (cell.get_property("text") or "").strip():
                            area = widget.get_cell_area(path, column)
                            at = widget.convert_bin_window_to_widget_coords(area.x, area.y)
                            yield cell.get_property("text"), *at, min(area.width, 240), area.height
            row = widget.get_model().iter_next(widget.get_model().get_iter(path))
            path = row and widget.get_model().get_path(row)
    elif isinstance(widget, Gtk.IconView):
        shown = widget.get_visible_range()
        model, words = widget.get_model(), [c for c in widget.get_cells() if isinstance(c, Gtk.CellRendererText)]
        for row in model if shown and words else ():
            found, area = widget.get_cell_rect(row.path, words[0])
            if found:
                yield f"fil {row.path}", area.x, area.y, area.width, area.height
    elif isinstance(widget, Gtk.TextView):
        buffer, at = widget.get_buffer(), widget.get_buffer().get_start_iter()
        while not at.is_end():
            end = at.copy()
            if not end.forward_word_end():
                break
            start = end.copy()
            start.backward_word_start()
            a, b = widget.get_iter_location(start), widget.get_iter_location(end)
            invisible = any(tag.get_property("invisible") for tag in start.get_tags())
            if not invisible and b.y == a.y and b.x > a.x:
                x, y = widget.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, a.x, a.y)
                yield buffer.get_text(start, end, False), x, y, b.x - a.x, a.height
            at = end


def hidden(widget):
    """Not drawn at all: the reset buttons that show only under the pointer, a tab's quiet x, what a
    closed Visa rapporten holds. And a list's headings: GTK gives no place for them that can be used."""
    if widget.get_ancestor(Gtk.TreeView) or any(not e.get_expanded() and e.get_label_widget() is not widget
                                                for e in [widget.get_ancestor(Gtk.Expander)] if e):
        return True
    while widget is not None:
        if not isinstance(widget, Gtk.Window) and widget.get_opacity() == 0 or widget.get_style_context().get_property(
                "opacity", widget.get_state_flags()) == 0:
            return True
        widget = widget.get_parent()
    return False


def note(kind, where, text, found, need, state):
    key = (where.split("/")[0], text[:40], state)
    kind.setdefault(key, []).append((variant, where, round(found[0], 2), found[1], found[2], need))


def look(window, where, state):
    global words_read
    picture = Picture(window)
    for widget in walk(window):
        if not widget.get_mapped() or hidden(widget):
            continue
        said = texts(widget)
        if said:
            text, layout, ox, oy = said
            if state == "rest" and (layout.is_ellipsized() or (
                    isinstance(widget, Gtk.Label) and widget.get_angle() == 0
                    and layout.get_pixel_size()[0] > widget.get_allocated_width() + 1)):
                cut.setdefault((where, text[:60]), []).append(variant)
            large = 0
            for word, x, y, w, h in pieces(layout, text):
                place = inside(widget, window, ox + x, oy + y, w, h)
                found = place and picture.contrast(*place)
                if not found:
                    continue
                words_read += 1
                symbol = not any(c.isalnum() for c in word)
                need = SYMBOL if symbol or large else TEXT
                if not widget.is_sensitive():
                    need = 2.0  # Off: exempt in WCAG, yet it must be possible to make out.
                if found[0] < need - .02:
                    note(problems, where, text, found, need, state + ("" if widget.is_sensitive() else " off"))
                    break
                if layout.is_ellipsized():  # What comes after … is not drawn.
                    break
        elif isinstance(widget, (Gtk.TreeView, Gtk.IconView, Gtk.TextView)):
            for text, x, y, w, h in list(cells(widget, state)):
                place = inside(widget, window, x, y, w, h)
                found = place and picture.contrast(*place)
                if found:
                    words_read += 1
                    if found[0] < TEXT - .02:
                        note(problems, where, text, found, TEXT, state)
        elif isinstance(widget, Gtk.Switch) and state == "rest":
            w, h = widget.get_allocated_width(), widget.get_allocated_height()
            place = inside(widget, window, 0, 0, w, h)
            found = place and picture.contrast(*place)
            if found and found[0] < SYMBOL - .02:
                note(problems, where, f"[reglage] {'på' if widget.get_active() else 'av'}", found, SYMBOL, state)
        elif isinstance(widget, Gtk.Image) and widget.get_storage_type() != Gtk.ImageType.EMPTY:
            w, h = widget.get_allocated_width(), widget.get_allocated_height()
            if w > 64 or w < 4:  # A picture, not a symbol.
                continue
            place = inside(widget, window, 0, 0, w, h)
            found = place and picture.contrast(*place)
            if found and found[0] < SYMBOL - .02 and widget.is_sensitive():
                parent = widget.get_ancestor(Gtk.Button) or widget
                name = parent.get_tooltip_text() or parent.get_name()
                note(problems, where, f"[symbol] {name}", found, SYMBOL, state)


def measure(window, where):
    window.queue_draw()
    pump(.05)
    look(window, where, "rest")
    if option("--pictures"):
        folder = Path(option("--pictures"))
        folder.mkdir(parents=True, exist_ok=True)
        window.check_resize()
        surface = cairo.ImageSurface(cairo.FORMAT_RGB24, window.get_allocated_width(), window.get_allocated_height())
        window.draw(cairo.Context(surface))
        surface.write_to_png(str(folder / f"{variant.replace('/', '-')}--{where.replace('/', '-')}.png"))
    under = [w for w in walk(window) if isinstance(w, (Gtk.Button, Gtk.ListBoxRow)) and w.get_mapped()]
    for widget in under:
        widget.set_state_flags(Gtk.StateFlags.PRELIGHT, False)
    lists = [w for w in walk(window) if isinstance(w, (Gtk.TreeView, Gtk.IconView)) and w.get_mapped()]
    kept = [(w, w.get_selection().get_mode()) for w in lists if isinstance(w, Gtk.TreeView)]
    for widget in lists:  # And everything in a list chosen.
        if isinstance(widget, Gtk.TreeView):
            widget.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
            widget.get_selection().select_all()
        elif widget.get_selection_mode() == Gtk.SelectionMode.MULTIPLE:
            widget.select_all()
    pump(.05)
    look(window, where, "pointer")
    for widget in lists:
        (widget.get_selection() if isinstance(widget, Gtk.TreeView) else widget).unselect_all()
    for widget, mode in kept:
        widget.get_selection().set_mode(mode)
    for widget in under:
        widget.unset_state_flags(Gtk.StateFlags.PRELIGHT)


def surfaces():
    """Every window, one at a time: (name, window). Each is closed before the next."""
    import settingspage
    win = app.window("files", ui.HOME)
    win.resize(1100, 900)
    pump(.4)
    yield "Hem", win
    win.current().load(ui.HOME / "Projekt")
    pump(.3)
    yield "Mapp", win
    win.current().menu()
    pump(.2)
    for window in Gtk.Window.list_toplevels():
        if isinstance(window.get_child(), Gtk.Menu) and window.get_mapped():
            yield "Meny", window
            window.get_child().cancel()
    pump(.1)
    Gio.File.new_for_path(str(ui.HOME / "Projekt/slask.txt")).replace_contents(b"slask", None, False, 0, None)
    Gio.File.new_for_path(str(ui.HOME / "Projekt/slask.txt")).trash(None)
    for kind, name in (("trash", "Papperskorgen"), ("keys", "Kortkommandon")):
        win.page(kind)
        pump(.3)
        yield name, win
    import openwith
    import widgets
    asked = []

    def answer(dialog):  # A question, held open while it is read.
        dialog.show_all()
        pump(.1)
        asked.append(dialog)
        return Gtk.ResponseType.CANCEL
    for name, ask in (("Fråga", lambda: widgets.confirm(win, "Radera Budget för alltid?", "Det går inte att ångra.", "Radera")),
                      ("Besked", lambda: widgets.message(win, "Det gick inte att öppna filen.")),
                      ("Öppna med", lambda: answer(openwith.OpenWith(win, ui.HOME / "Projekt/hej.py", "text/x-python")))):
        with patch.object(Gtk.Dialog, "run", answer), patch.object(Gtk.Dialog, "destroy", lambda _d: None):
            ask()
        for dialog in asked:
            yield name, dialog
            Gtk.Widget.destroy(dialog)
        asked.clear()
    import authwindow
    import auth
    request = auth.Request("org.freedesktop.policykit.exec", "Lösenord behövs för att installera GIMP", "1", "klart")
    with patch.object(authwindow.Window, "begin", lambda _self: None):
        window = authwindow.Window(app, request, lambda: None)
    window.say("Fel lösenord. Försök igen.")
    pump(.2)
    yield "Lösenord", window
    window.destroy()
    programs = win.page("apps")
    pump(.5)
    yield "Program", win
    import catalog
    for key in (*catalog.KEYS[:2], "store"):
        programs.pick(key)
        pump(.15)
        yield f"Program/{key}", win
    settings = win.page("settings")
    for title in settingspage.SECTIONS:
        settings.select(title)
        pump(.2)
        yield f"Inställningar/{title}", win
    win.destroy()
    app.open_view(["search"])
    pump(.2)
    for text in ("", "amiga", "zqzq", "ljud", "? hur byter jag"):
        app.sok.entry.set_text(text)
        pump(.1)
        yield f"Sök/{text}", app.sok.window
    app.sok.close()
    import notes
    import notesapp
    base = notes.root(ui.HOME)
    page = base / "Min vecka/Att göra/Veckan.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text("# Veckan\n\n- [x] Handla\n- [ ] Ring mamma\n\n> Lugnt tempo\n\nEn **sak** i taget, `kod` och [länk](https://klart.se).\n")
    window = notesapp.Window(app, base.resolve())
    window.start(page)
    window.show_all()
    pump(.4)
    yield "Anteckningar", window
    window.destroy()
    import ai
    import aiwindow
    window = aiwindow.Window(app)
    window.show_all()
    for mode in ai.MODES:
        window.switch(mode)
        pump(.15)
        yield f"AI/{mode}", window
    window.destroy()
    import welcome
    import xdg
    before = set(Gtk.Window.list_toplevels())
    welcome.show(app, xdg.config())
    pump(.3)
    for window in set(Gtk.Window.list_toplevels()) - before:
        if window.get_mapped():
            yield "Välkommen", window
        window.destroy()
    import gamemessage
    import retro
    game = ui.HOME / "spel.d64"
    game.write_bytes(b"\0" * 64)
    try:
        retro.command(game, ui.HOME, which=lambda *_a, **_k: None)
    except retro.Missing as err:
        with patch.object(gamemessage, "installable", return_value=True):
            window = gamemessage.GameMessage(err)
        window.show_all()
        pump(.2)
        yield "Spelbesked", window
        window.destroy()
    finally:
        game.unlink()
    import health
    import healthsettings
    old = dict(klart="0.5.0~alpha20", os="Debian GNU/Linux 13 (trixie)", kernel="6.12", cpu="Intel Core i5-3320M",
               cores=4, avx2=True, gpus=["Intel"], ram_gb=3.8, available_gb=0.3, swap_gb=2.0, swap_used_gb=1.4,
               home_free_gb=3.2, home_total_gb=120.0, desktop="wayfire", glass=True, index_files=True,
               boot_s=74.0, slowest=["31.2s NetworkManager-wait-online.service"], temp_c=88, battery_pct=52,
               models_gb=3.1, ai_fits=("qwen3.5:0.8b", "qwen2.5-coder:0.5b"), top_memory=["firefox 912 MiB"],
               failed=["cups.service"], trash_mb=1400, thumbnails_mb=380, reboot_needed=False, updates_days=1,
               live=False, ai_text="", ai_code="")
    win = app.window("settings")
    win.resize(1100, 900)
    settings = win.current()
    settings.select("System")
    healthsettings.show(settings, old, health.findings(old))
    pump(.2)
    yield "Datorns hälsa", win
    win.destroy()
    import installerapp
    before = set(Gtk.Window.list_toplevels())
    window = installerapp.Window(app)
    pump(.3)
    stack = next((w for w in walk(window) if isinstance(w, Gtk.Stack)), None)
    for number, child in enumerate(stack.get_children() if stack else [None]):
        if child is not None:
            stack.set_visible_child(child)
            pump(.1)
        yield f"Installera/{number}", window
    window.destroy()


chosen = option("--themes")
themes = [k if k != "klart" else "" for k in chosen.split(",")] if chosen else list(palette.PALETTES)
for key in themes:
    for dark in (False, True):
        if not dark and palette.dark_only(key):
            continue
        variant = f"{key or 'klart'}/{'mörk' if dark else 'ljus'}"
        started = time.monotonic()
        assert app.change(theme=key, dark=dark)
        pump(.2)
        for where, window in surfaces():
            try:
                measure(window, where)
            except Exception as err:  # noqa: BLE001 - every window is tried, whatever one does.
                skipped.append(f"{variant} {where}: {type(err).__name__}: {err}")
        print(f"{variant}: {words_read} ord, {len(problems)} svaga, {time.monotonic() - started:.0f} s", flush=True)

for (where, text, state), seen in sorted(problems.items(), key=lambda item: (-len(item[1]), item[0])):
    worst = min(seen, key=lambda s: s[2])
    print(f"WEAK {where} · {state} · {text!r}: {worst[2]} (krav {worst[5]}) {worst[3]} på {worst[4]} i {worst[0]}; "
          f"{len(seen)} lägen: {', '.join(sorted({s[0] for s in seen}))}", flush=True)
for (where, text), seen in sorted(cut.items()):
    print(f"CUT {where}: {text!r} i {len(seen)} lägen: {', '.join(sorted(set(seen)))}", flush=True)
for line in sorted(set(skipped)):
    print("SKIP", line, flush=True)
if saved is None:
    PREFS.unlink(missing_ok=True)
else:
    PREFS.write_text(saved)
print(f"{words_read} ord mätta, {len(problems)} svaga, {len(cut)} avhuggna, {len(skipped)} hoppade över", flush=True)
if (problems or skipped) and not REPORT:
    sys.exit(1)
print("PASS every word in KLART's windows can be read in every theme", flush=True)
