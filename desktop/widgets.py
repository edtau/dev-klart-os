"""Shared GTK helpers, preferences and style for the KLART workspace windows."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import weakref

# Labwc draws KLART's title bars itself. Under Wayfire GTK draws them (headerbar in klart.css),
# so they can be glass with the window and keep monochrome buttons on the right.
os.environ["GTK_CSD"] = "1" if os.environ.get("XDG_CURRENT_DESKTOP", "").lower() == "wayfire" else "0"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib, Pango
# GTK 3 takes the Wayland app id from the program name, which would be "ui.py".
# Focus mode groups windows by app id, so every KLART window shares this one.
GLib.set_prgname("se.klart.Workspace")
from model import Preferences, app_environment, before_start
import lang
from lang import T
import design
import palette
import wallpapers
import xdg

HERE = Path(__file__).resolve().parent
HOME = Path.home()
POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="klart")
PREFS = Preferences(xdg.preferences())
P = PREFS.values
lang.use(P["language"])
lang.follow_gettext(P["language"])  # GTK's own words (file dialogs, menus) in the same language.
CSS = Gtk.CssProvider()


_COLOURS = {}  # The picture last asked about, and its colours.
COLOURS_FILE = xdg.cache() / "klart/bildens-farger.json"
TINT_FILE = xdg.cache() / "klart/tint"
_HINT = [...]  # What this program last wrote to TINT_FILE.


def decoded_colours(path):
    """(average, darkest, lightest) colour of a picture, or None when it cannot be read."""
    try:
        small = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 32, 18, False)
    except GLib.Error:
        return None
    n, stride, raw = small.get_n_channels(), small.get_rowstride(), small.get_pixels()
    rows = b"".join(raw[y * stride:y * stride + small.get_width() * n] for y in range(small.get_height()))
    return (palette.average(rows, n), *palette.extremes(rows, n))


def picture_colours(path):
    """The same, without reading the picture more than once. Every program asks before its first
    window, and a large photo takes longer to read than the rest of the start. A wallpaper pack's
    colours are known already; another picture's are kept here, and in a file for the next program."""
    known = wallpapers.colours(path)
    if known:
        return tuple(known)
    try:
        key = (str(path), Path(path).stat().st_mtime_ns)
    except OSError:
        return None
    if key not in _COLOURS:
        _COLOURS.clear()
        _COLOURS[key] = wallpapers.remembered(COLOURS_FILE, key)
        if _COLOURS[key] is None:
            _COLOURS[key] = decoded_colours(path)
            if _COLOURS[key]:
                wallpapers.remember(COLOURS_FILE, key, _COLOURS[key])
    return _COLOURS[key]


def wallpaper_tint():
    """Average colour of the wallpaper, or None when the setting is off or it cannot be read."""
    found = (palette.FLAT,) if P["flat"] else P["tint"] and picture_colours(wallpaper())
    tint = found[0] if P["tint"] and found else None
    if _HINT != [tint]:  # Search (fuzzel, started by the klart command) reads the same from here.
        _HINT[0] = tint
        try:
            if tint:
                TINT_FILE.parent.mkdir(parents=True, exist_ok=True)
                TINT_FILE.write_text(tint)
            else:
                TINT_FILE.unlink(missing_ok=True)
        except OSError:
            pass
    return tint


def wallpaper_extremes():
    """The darkest and lightest colour of what lies behind the windows, for the contrast guard
    (palette.guarded_alpha): the plain colour, the picture's, or black and white when the picture
    cannot be read. Whether or not the windows take its colour."""
    if P["flat"]:
        return (palette.FLAT,)
    found = picture_colours(wallpaper())
    return found[1:] if found else palette.EXTREMES


def colors():
    """The palette in use: light or dark, coloured a little by the wallpaper (KLART LUFT)."""
    return palette.tinted(P["dark"], wallpaper_tint())


class Notice:
    """KLART LUFT: no status bar. A quiet line at the bottom that is there only while it has
    something to say: a message, progress or an error. An empty text hides it."""

    def __init__(self, parent, text="", limit=60):
        self.bar = add(parent, box(space=12, cls="status"))
        self.label = add(self.bar, label(text, limit=limit), True)
        self.bar.set_no_show_all(True)
        self.label.show()
        self.bar.set_visible(bool(text))

    def set_text(self, text):
        self.label.set_text(T(text))
        self.bar.set_visible(bool(text))

    def get_text(self):
        return self.label.get_text()

    def set_tooltip_text(self, text):
        self.label.set_tooltip_text(text)


def glass_active():
    """Frosted glass needs Wayfire, which blurs behind KLART's windows. Labwc cannot."""
    return bool(P["glass"]) and os.environ.get("XDG_CURRENT_DESKTOP", "").lower() == "wayfire"


def glass(window):
    """KLART LUFT: let the window be frosted glass when the session can blur behind it.
    The see-through visual is chosen once, before the window is shown; the look itself follows
    the setting from then on (style)."""
    if not glass_active():
        return
    visual = window.get_screen().get_rgba_visual()
    if visual is not None:
        window.set_visual(visual)
        window.klart_glass = True
        window.get_style_context().add_class("glass")


# Surfaces see-through, text never. Reading and writing areas are more opaque than bars.
GLASS_CSS = """
window.glass, window.glass.background { background: alpha(@paper, %(window)s); }
window.glass viewport, window.glass scrolledwindow, window.glass treeview, window.glass list,
window.glass row, window.glass notebook, window.glass stack, window.glass .paper,
window.glass .grid-page, window.glass iconview.files, window.glass treeview header button,
window.glass .status, window.glass textview { background: transparent; }
window.glass .bar, window.glass .side, window.glass .side-foot, window.glass notebook > header { background: alpha(@panel, %(panel)s); }
window.glass notebook > header > tabs > tab:checked { background: alpha(@paper, %(reading)s); }
window.glass textview text, window.glass .reading { background: alpha(@paper, %(reading)s); }
window.glass .reading textview text, window.glass .reading entry.pagetitle { background: transparent; }
window.glass headerbar, window.glass .titlebar { background: alpha(@tabs, %(title)s); }
window.glass headerbar:backdrop, window.glass .titlebar:backdrop { background: alpha(@panel, %(title)s); }
window.glass headerbar.quiet, window.glass headerbar.quiet:backdrop { background: alpha(@paper, %(window)s); }
window.glass headerbar button.titlebutton { background: transparent; border: 0; }
window.glass headerbar button.titlebutton:hover { background: alpha(@sel, 0.95); }
window.glass entry { background: alpha(@ink, 0.06); border-color: transparent; }  /* As a button: paper on glass that is nearly paper was a field nobody saw. */
window.glass button { background: alpha(@ink, 0.06); border-color: transparent; }
window.glass button.flat, window.glass .side button, window.glass .side-foot button,
window.glass headerbar.combined button { background: transparent; }
window.glass flowbox.cards button:not(.current):not(:hover),
window.glass button.theme-row:not(.current):not(:hover) { background: transparent; }
window.glass row:selected, window.glass treeview:selected, window.glass row:hover { background: alpha(@sel, 0.95); }
window.glass button:hover, window.glass headerbar.combined button:hover,
window.glass .side button:hover, window.glass .side-foot button:hover { background: alpha(@ink, 0.07); }
window.glass .side button.current, window.glass .side list row:selected { background: alpha(@sel, 0.95); }
window.glass iconview.files:selected { background-color: alpha(@sel, 0.95); }
window.glass separator { background: alpha(@line, 0.5); }
window.glass .side separator, window.glass .side-foot separator { background: transparent; }
window.glass.switcher .frame { background: alpha(@panel, %(window)s); }
window.glass.sok, window.glass.sok.background { background: transparent; }
window.glass.sok .frame { background: alpha(@paper, %(window)s); }
window.glass.sok entry { background: transparent; }
window.glass.sok button.hit:not(.current) { background: transparent; }
"""


# A maximised window on a big screen (Sheet): the window itself is a veil over everything behind it
# and the sheet lies on it, opaque. Wayfire blurs behind the veil; without that it is denser.
VEIL_CSS = """
window.veiled, window.veiled.background, window.veiled.csd.background { background: alpha(@tabs, 0.94); border-radius: 0; }
window.veiled.glass, window.veiled.glass.background { background: alpha(@tabs, 0.88); }
window.veiled .sheet { background: @paper; box-shadow: 0 10px 30px alpha(black, 0.16), 0 2px 6px alpha(black, 0.08); }
"""


def use_style(screen=None):
    """KLART's colours and CSS for every window of this program. style() keeps them up to date."""
    Gtk.StyleContext.add_provider_for_screen(screen or Gdk.Screen.get_default(), CSS,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    style()


def style():
    palette.choose(P["theme"])  # First: every colour below comes from the chosen theme.
    data = "".join(f"@define-color {key} {value};\n" for key, value in colors().items())
    # Frosted: the blurred desktop shows faintly through the window; text, lists and buttons
    # lie on layers opaque enough for WCAG AA contrast whatever is behind (palette.GLASS).
    # The contrast guard raises a layer where the theme's text would read worse over this picture.
    glassy = GLASS_CSS % palette.glass_layers(P["dark"], wallpaper_extremes())
    # A theme with its own type (palette.THEMES, C64 in JetBrains Mono) after klart.css, so it wins.
    font = "" if palette.SANS == "Inter" else f'* {{ font-family: "{palette.SANS}", monospace; }}\n'
    sheet = design.css((HERE / "klart.css").read_text())
    CSS.load_from_data((data + f"@define-color nav {palette.NAV};\n" + sheet + design.roomy(sheet)
                        + palette.evening_css(P["dark"]) + glassy + font + VEIL_CSS).encode())
    for image, name, size in list(_GLYPHS):
        _draw_glyph(image, name, size)
    for window in Gtk.Window.list_toplevels():
        if getattr(window, "klart_glass", False):
            context = window.get_style_context()
            (context.add_class if P["glass"] else context.remove_class)("glass")
    settings = Gtk.Settings.get_default()
    settings.set_property("gtk-enable-animations", P["motion"])
    # What klart.css says nothing of (GTK's file chooser, a pop-up list) turns with the rest while
    # KLART runs. Only when it differs: GTK reads its theme again.
    if settings.get_property("gtk-application-prefer-dark-theme") != bool(P["dark"]):
        settings.set_property("gtk-application-prefer-dark-theme", bool(P["dark"]))
    # Title bars GTK draws itself (Wayfire): minimise, maximise and close on the right. Only once:
    # setting it makes every header bar build its buttons again.
    layout = ":minimize,maximize,close"
    if settings.get_property("gtk-decoration-layout") != layout:
        settings.set_property("gtk-decoration-layout", layout)


_WATCH = []


RESTYLED = ("dark", "theme", "pack", "phase")  # New CSS: the colours, or the picture that tints them.
FOLLOWED = (*RESTYLED, "glass", "terminal_glass")


def follow(changed, window=None):
    """For KLART's own programs: switch light and dark when the desktop does.

    The workspace writes the preferences file; this reads it again and restyles. changed()
    runs after the CSS, for colours a program sets in code (text tags). Anteckningar and AI open in
    the workspace itself, where P has changed already when the file is read: what changed() last saw
    decides, not what P held a moment ago. With their window they stop listening when it closes.
    """
    monitor = Gio.File.new_for_path(str(PREFS.path)).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
    seen = {key: P[key] for key in FOLLOWED}

    def reload(*_):
        before = {key: P[key] for key in RESTYLED}
        PREFS.reload()
        if any(P[key] != before[key] for key in RESTYLED):
            style()
        if any(P[key] != seen[key] for key in FOLLOWED):
            seen.update({key: P[key] for key in FOLLOWED})
            changed()  # Also Frostat glas and Genomskinlig terminal: no new CSS, but the program's own look.
    monitor.connect("changed", reload)
    _WATCH.append(monitor)  # Kept alive as long as the program runs.
    if window is not None:
        window.connect("destroy", lambda *_: (monitor.cancel(), _WATCH.remove(monitor)))
    return monitor


def loosely(method, otherwise=None):
    """A method for GTK's set_..._func, without holding on to its object. Python's garbage collector
    follows signals, but not these: a closed window would stay in memory for good. otherwise is
    the answer when the object has gone."""
    kept = weakref.WeakMethod(method)

    def call(*args):
        found = kept()
        return found(*args) if found is not None else otherwise
    return call


def mark(widget, cls, enabled=True):
    context = widget.get_style_context()
    (context.add_class if enabled else context.remove_class)(cls)
    return widget


def box(vertical=False, space=0, cls=None):
    item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                   spacing=space)
    return mark(item, cls) if cls else item


def add(parent, widget, grow=False):
    parent.pack_start(widget, grow, grow, 0)
    return widget


def label(text, cls=None, limit=None, raw=False):
    """A label. Fixed interface text is translated; raw=True for names of files and programs."""
    item = Gtk.Label(label=text if raw else T(text), xalign=0)
    if limit:
        item.set_ellipsize(Pango.EllipsizeMode.END)
        item.set_max_width_chars(limit)
    return mark(item, cls) if cls else item


_GLYPHS = []  # (image, glyph name, pixel size) that follow light and dark.


def glyph_image(name, size=None):
    """A Gtk.Image with one of KLART's thin glyphs (icons.GLYPHS), redrawn when the theme turns."""
    size = size or design.GLYPH
    image = Gtk.Image()
    _GLYPHS.append((image, name, size))

    def forget(gone):
        _GLYPHS[:] = [entry for entry in _GLYPHS if entry[0] is not gone]
    image.connect("destroy", forget)
    _draw_glyph(image, name, size)
    return image


def _draw_glyph(image, name, size):
    import icons
    picture = icons.render_svg(icons.glyph_svg(name, P["dark"]), size)
    if picture is not None:
        image.set_from_pixbuf(picture)


def button(title, action, *, glyph=None, side=False, raw=False, icon=None):
    """A button. side: a side-panel link, a word alone; only Hem has a glyph in front (icon).
    icon without side: the glyph alone, monochrome, with the title as tooltip and accessible name."""
    title = title if raw else T(title)
    b = Gtk.Button()
    if icon and not side:
        b.set_image(glyph_image(icon))
        b.set_always_show_image(True)
        mark(b, "flat")
        mark(b, "glyph")
        b.set_tooltip_text(title)
    elif side:
        if icon:
            inner = box(space=10)
            add(inner, glyph_image(icon))
            add(inner, label(title, limit=24, raw=True), True)
            b.add(inner)
        else:
            b.add(label(title, limit=24, raw=True))
    else:
        b.set_label(glyph or title)
    b.get_accessible().set_name(title)
    if glyph:
        mark(b, "flat")
        mark(b, "glyph")
        b.set_tooltip_text(title)
    b.connect("clicked", lambda *_: action())
    return b


class Column(Gtk.Bin):
    """Its child in the middle, never wider than widest: a row's name and its control stay together
    however wide the page is. Narrower pages are filled as before."""

    def __init__(self, child, widest=design.COLUMN):
        super().__init__()
        self.widest = widest
        self.add(child)

    def do_get_preferred_height_for_width(self, width):
        return self.get_child().get_preferred_height_for_width(min(width, self.widest))

    def do_size_allocate(self, area):
        self.set_allocation(area)
        self.place(area.x + max(0, area.width - self.widest) // 2, area.y,
                   min(area.width, self.widest), area.height)

    def place(self, x, y, width, height):
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = x, y, width, height
        self.get_child().size_allocate(rect)


class Sheet(Column):
    """The whole content of one of KLART's windows. Maximised on a big screen it becomes a sheet in
    the middle, almost as high as the screen and no wider than its content has use for, with text a
    step larger, and the window around it a veil that hides what lies behind. Maximera once more
    fills the screen (fill), for what has use for all of it, and a third time goes back. Everywhere
    else, in full screen (Super + F) too, it fills the window. A double-click on the veil goes back
    at once."""

    def __init__(self, window, child, widest, changed=None):
        super().__init__(child, widest)
        self.window, self.shown, self.changed = window, False, changed
        self.whole = False  # Maximera once more: the whole screen, until the window is not maximised.
        window.klart_sheet = self
        mark(child, "sheet")
        window.add(self)
        window.connect("window-state-event", self.state)
        window.connect("configure-event", self.follow)  # Moved to another screen, or its scale changed.
        window.connect("button-press-event", self.pressed)

    def wanted(self, width):
        """Maximised, not filled, not in full screen, and this wide."""
        surface = self.window.get_window()
        state = surface.get_state() if surface else Gdk.WindowState(0)
        return (not self.whole and bool(state & Gdk.WindowState.MAXIMIZED)
                and not state & Gdk.WindowState.FULLSCREEN and width >= design.BIG)

    def across(self):
        """The screen's width, or the window's own while it is on no screen."""
        surface = self.window.get_window()
        monitor = surface.get_display().get_monitor_at_window(surface) if surface else None
        return monitor.get_geometry().width if monitor else self.window.get_allocated_width()

    def fill(self):
        self.whole = True
        self.follow()

    def state(self, _window, event):
        maximised = Gdk.WindowState.MAXIMIZED
        if event.changed_mask & maximised and not event.new_window_state & maximised:
            self.whole = False  # The next Maximera is a sheet again.
        return self.follow()

    def follow(self, *_):
        """The screen's width is known before the window has got it, so the veil comes with the sheet
        and not a frame after."""
        return self.turn(self.wanted(self.across()))

    def settle(self):
        """The width the window did get decides in the end. A window opened maximised is not on any
        screen yet, and with mirrored screens GDK may name the smaller one."""
        return self.turn(self.wanted(self.get_allocated_width()))

    def turn(self, shown):
        """The veil and the larger text come and go with the sheet."""
        if shown != self.shown:
            self.shown = shown
            mark(self.window, "veiled", shown)
            mark(self.window, "roomy", shown)
            self.queue_resize()
            header = getattr(self.window, "klart_header", None)
            if header is not None:
                header.symbol()
            if self.changed is not None:
                self.changed()
        return False

    def do_get_preferred_height_for_width(self, width):
        return self.get_child().get_preferred_height_for_width(min(width, self.widest) if self.shown else width)

    def do_size_allocate(self, area):
        self.set_allocation(area)
        shown = self.wanted(area.width)
        if shown != self.shown:
            GLib.idle_add(self.settle)
        if shown:
            x, y, width, height = design.sheet(area.width, area.height, self.widest)
            self.place(area.x + x, area.y + y, width, height)
        else:
            self.place(area.x, area.y, area.width, area.height)

    def pressed(self, window, event):
        if not self.shown or event.type != Gdk.EventType._2BUTTON_PRESS or event.button != 1:
            return False
        place = self.get_child().get_allocation()
        beside = event.window == window.get_window() and not (
            place.x <= event.x < place.x + place.width and place.y <= event.y < place.y + place.height)
        if beside:
            window.unmaximize()
        return beside


class CombinedHeader(Gtk.EventBox):
    """KLART LUFT 2.0's combined header for KLART's own windows: navigation or tools to the left,
    the window's name in the middle, tools and then Minimera, Maximera and Stäng to the right, in
    one row $header high instead of a title bar and a toolbar.

    It sits at the top of the window's content, under an empty title bar: GTK hides a real title
    bar in full screen, and then the fields in it could not be typed in. The empty title bar keeps
    the window's own border, shadow and resize edges. The header is the window's handle, as a
    title bar is: drag it to move the window, double-click it for what Maximera does (step),
    right-click it for the window menu. A window without its own middle part shows its title,
    "Välkommen · Anteckningar", with the program's name quieter.

    GTK's Maximera knows two steps, KLART's has three on a big screen: a sheet, the whole screen and
    back (Sheet). The middle one is taken here, before the press reaches GTK's button."""

    def __init__(self, window, start=(), end=(), title=None, place=True):
        super().__init__()
        self.window, self.press, self.show_place = window, None, place
        self.grew = None  # When Maximera was pressed: a double-click on it is both steps.
        self.listening = False
        window.klart_header = self
        self.bar = mark(Gtk.HeaderBar(show_close_button=True), "combined")
        self.add(self.bar)
        for part in start:
            self.bar.pack_start(part)
        for part in end:
            self.bar.pack_end(part)
        if title is None:
            title = box(space=6)
            self.place = add(title, label("", "title", limit=40, raw=True))
            self.app = add(title, label("", "app-name", limit=20, raw=True))
            window.connect("notify::title", lambda *_: self.retitle())
            self.retitle()
        self.bar.set_custom_title(title)
        window.connect("destroy", lambda *_: title.destroy())  # GTK only lets go of it, and tabs held the window.
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect("button-press-event", self.pressed)
        self.connect("motion-notify-event", self.dragged)
        self.connect("button-release-event", lambda *_: setattr(self, "press", None))
        self.second = Gtk.GestureMultiPress(widget=window, button=1,
                                            propagation_phase=Gtk.PropagationPhase.CAPTURE)
        self.second.connect("pressed", self.second_pressed)
        self.second.connect("released", lambda *_: window.klart_sheet.fill())
        self.bar.connect("realize", self.shown_first)
        empty = mark(box(), "no-titlebar")
        window.set_titlebar(empty)
        empty.show()
        mark(window, "combined-header")

    def retitle(self):
        """The window's title in the middle: the place in full, the program's name quieter."""
        text = self.window.get_title() or ""
        place, _sep, app = text.rpartition("·")
        if not place:
            place, app = app, ""
        if not self.show_place:
            # The window shows its place itself, large, as Anteckningar its page: the header says
            # only which program it is (KLART LUFT: each thing once).
            place, app = app or place, ""
        self.place.set_text(place.strip())
        self.app.set_text(("·  " + app.strip()) if app.strip() else "")

    def translate(self):
        """GTK's Minimera, Maximera and Stäng built again, with their names in the new language."""
        self.bar.set_show_close_button(False)
        self.bar.set_show_close_button(True)
        self.symbol()

    def maximise_button(self):
        """GTK's own Maximera in the header, or None. It is a new one after every change of state."""
        found = []

        def look(widget):
            if widget.get_style_context().has_class("maximize"):
                found.append(widget)
            elif isinstance(widget, Gtk.Box):
                widget.forall(look)
        self.bar.forall(look)
        return found[0] if found else None

    def shown_first(self, _bar):
        """GTK builds new buttons after every change of state, and listens for it from when the bar
        got into its window. This must come after that, so not until now."""
        if not self.listening:
            self.listening = True
            self.window.connect_after("window-state-event", lambda *_: self.symbol())

    def symbol(self):
        """Maximera shows what it does next: on a sheet there is more to fill, so not yet GTK's
        symbol for going back."""
        button, sheet = self.maximise_button(), getattr(self.window, "klart_sheet", None)
        image = button.get_child() if button is not None else None
        if isinstance(image, Gtk.Image) and sheet is not None and self.window.is_maximized():
            image.set_from_icon_name(f"window-{'maximize' if sheet.shown else 'restore'}-symbolic", Gtk.IconSize.MENU)
            button.get_accessible().set_name(T("Fyll skärmen") if sheet.shown else T("Återställ"))
        return False

    def step(self):
        """What a double-click on the header does, the same as Maximera: the sheet, the whole
        screen, back. On a small screen there is no sheet, and so only two."""
        window, sheet = self.window, getattr(self.window, "klart_sheet", None)
        if sheet is not None and sheet.shown:
            sheet.fill()
        else:
            (window.unmaximize if window.is_maximized() else window.maximize)()

    def second_pressed(self, gesture, _count, x, y):
        """Only Maximera on a sheet is taken from GTK, and the second press of a double-click on
        Maximera: by then the window has grown and the button is no longer under the pointer."""
        button, sheet = self.maximise_button(), getattr(self.window, "klart_sheet", None)
        over = False
        if button is not None and button.get_mapped():
            left, top = button.translate_coordinates(self.window, 0, 0)
            over = 0 <= x - left < button.get_allocated_width() and 0 <= y - top < button.get_allocated_height()
        now = Gtk.get_current_event_time()
        quick = (self.grew is not None and sheet is not None and sheet.across() >= design.BIG
                 and now - self.grew <= Gtk.Settings.get_default().get_property("gtk-double-click-time"))
        self.grew = now if over and not quick and not self.window.is_maximized() else None
        take = quick or (over and sheet is not None and sheet.shown)
        gesture.set_state(Gtk.EventSequenceState.CLAIMED if take else Gtk.EventSequenceState.DENIED)
        if quick:
            sheet.fill()  # Not on release: the window may be growing under a slow click.

    def pressed(self, _widget, event):
        if event.button == 1 and event.type == Gdk.EventType._2BUTTON_PRESS:
            self.press = None
            self.step()
        elif event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            self.press = (event.x_root, event.y_root, event.time)
        elif event.button == 3:
            self.window_menu(event)
        return False

    def window_menu(self, event):
        """Labwc has a menu for windows, with Alltid överst. Wayfire has none: there KLART shows what the
        window can do by itself, with the same words and keys."""
        window, sheet = self.window, getattr(self.window, "klart_sheet", None)
        if os.environ.get("XDG_CURRENT_DESKTOP", "").lower() == "labwc":
            window.get_window().show_window_menu(event)
            return None
        rows = [("Minimera   Super + M", window.iconify)]
        if not window.is_maximized():
            rows.append(("Maximera   Super + ↑", window.maximize))
        else:
            if sheet is not None and sheet.shown:
                rows.append(("Fyll skärmen", sheet.fill))
            rows.append(("Återställ   Super + ↓", window.unmaximize))
        whole = window.get_window().get_state() & Gdk.WindowState.FULLSCREEN
        rows.append(("Lämna helskärm   Super + F", window.unfullscreen) if whole else
                    ("Helskärm   Super + F", window.fullscreen))
        return menu(self, [*rows, None, ("Stäng   Alt + F4", window.close)], event)

    def dragged(self, _widget, event):
        """A move starts once the pointer has gone a little way, so a double-click still arrives."""
        if self.press is None or not event.state & Gdk.ModifierType.BUTTON1_MASK:
            return False
        x, y, time = self.press
        threshold = Gtk.Settings.get_default().get_property("gtk-dnd-drag-threshold")
        if abs(event.x_root - x) > threshold or abs(event.y_root - y) > threshold:
            self.press = None
            self.window.begin_move_drag(1, int(x), int(y), time)
        return False


class HeaderSearch(Gtk.Box):
    """KLART LUFT 2.0: a search in the combined header that waits behind its symbol. A click,
    Ctrl + F (the page's find) or simply typing on the page (type) shows the field; Esc clears it
    and it goes back to its symbol, as it does when it loses focus empty."""

    def __init__(self, placeholder, name, width=16):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.symbol = add(self, button(T(placeholder) + " · Ctrl + F", self.open, icon="search", raw=True))
        self.entry = add(self, Gtk.SearchEntry(placeholder_text=T(placeholder), width_chars=width))
        self.entry.set_no_show_all(True)
        self.entry.get_accessible().set_name(T(name))
        mark(self.entry, "quiet-search")
        self.entry.connect("focus-out-event", lambda *_: self.close(keep=True) or False)

    def open(self):
        self.symbol.hide()
        self.entry.show()
        self.entry.grab_focus()
        self.entry.select_region(0, -1)

    def type(self, char):
        """Typing on the page searches at once: "te" in Program shows Terminal."""
        self.open()
        self.entry.set_text(char)
        self.entry.set_position(-1)

    def close(self, keep=False):
        """Back to the symbol; with keep, only when nothing is typed in it."""
        if keep and self.entry.get_text():
            return
        self.entry.hide()
        self.symbol.show()


def scroll(widget, horizontal=Gtk.PolicyType.NEVER):
    sw = Gtk.ScrolledWindow()
    sw.set_policy(horizontal, Gtk.PolicyType.AUTOMATIC)
    sw.add(widget)
    return sw


def run_async(work, done, failed):
    def finish(future):
        try:
            result = future.result()
        except Exception as error:
            failed(error)
        else:
            done(result)
        return False
    POOL.submit(work).add_done_callback(lambda future: GLib.idle_add(finish, future))


class MenuRow(Gtk.MenuItem):
    """A row in a menu: what it does to the left and its keys to the right, quieter, so both can be
    read down the menu. Written together with three spaces between: "Ny mapp   Ctrl + Shift + N"."""

    def __init__(self, text):
        super().__init__()
        self.text = text
        title, _, keys = text.partition("   ")
        line = box(space=design.CONTENT)
        add(line, label(title, raw=True), True)
        if keys:
            add(line, label(keys, "keys", raw=True))
        self.add(line)
        self.get_accessible().set_name(" ".join(text.split()))

    def get_label(self):
        return self.text


def menu_rows(entries):
    """(title, action) rows. None is a little space, never a line; a row whose action is None is
    dimmed, and one whose action is a list opens those rows beside it."""
    shown = Gtk.Menu(reserve_toggle_size=False)  # No empty column for ticks: there are none.
    for entry in entries:
        if entry is None:
            shown.append(mark(Gtk.SeparatorMenuItem(), "space"))
            continue
        title, action = entry
        item = MenuRow(T(title))
        item.set_sensitive(action is not None)
        if isinstance(action, list):
            item.set_submenu(menu_rows(action))
        elif action is not None:
            item.connect("activate", lambda _i, run=action: run())
        shown.append(item)
    shown.show_all()
    return shown


def menu(owner, entries, event=None, at=None):
    """A menu, open (menu_rows). After a click it opens at the pointer (event). From the keyboard it
    opens under the widget it is about (at), or in the owner's upper corner. It leaves memory once it
    has closed."""
    shown = menu_rows(entries)
    shown.attach_to_widget(owner, None)
    # The chosen row runs right after the menu has closed: gone when both are done.
    shown.connect("deactivate", lambda closed: GLib.idle_add(closed.destroy))
    if event is not None:
        shown.popup_at_pointer(event)
    elif at is not None:
        shown.popup_at_widget(at, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
    else:
        shown.popup_at_widget(owner, Gdk.Gravity.NORTH_EAST, Gdk.Gravity.NORTH_EAST, None)
    return shown


def close_menus():
    """GTK lets no window close while a menu is open in the program, so Logga ut closes them first."""
    for window in Gtk.Window.list_toplevels():
        if isinstance(window.get_child(), Gtk.Menu):
            window.get_child().cancel()


def quiet_titlebar(window, close=True):
    """A small window's own header: no title row of its own, since the heading inside already says
    what the window is (Välkomstbladet, spelbeskedet, Snabbvisning, Radera för alltid). Only × when
    close, never Minimera or Maximera, and no buttons at all where Avbryt and Esc already close.
    The window keeps its title for Alt + Tab and the screen reader. Being GTK's own header, it looks
    the same in Wayfire and Labwc, and the strip still moves the window."""
    bar = mark(Gtk.HeaderBar(show_close_button=close), "quiet")
    bar.set_decoration_layout(":close" if close else "")
    # GTK gives the window its header's title when the header is set: the same title, never shown,
    # since the empty custom title takes its place.
    bar.set_title(window.get_title())
    bar.set_custom_title(box())
    window.set_titlebar(bar)
    mark(window, "quiet-header")
    bar.show_all()
    return bar


def question(owner, title, heading, text=None):
    """(dialog, page, buttons): one of KLART's own small windows for a question or a message, the
    words on top and the buttons in a row under them. Not GTK's MessageDialog: that one keeps the
    light or dark it had when the program started, whatever KLART has turned to since."""
    dialog = Gtk.Dialog(transient_for=owner, modal=True, destroy_with_parent=True, title=title)
    mark(dialog, "confirm")
    dialog.set_resizable(False)
    quiet_titlebar(dialog, close=False)  # The buttons and Esc close; the title would only say it again.
    page = box(True, space=10, cls="paper")
    page.set_border_width(design.CONTENT)
    for words, cls in ((heading, "message-title"), (text, None)):
        if words:
            line = add(page, label(words, cls, raw=True))
            line.set_line_wrap(True)
            line.set_max_width_chars(46)
    buttons = add(page, box(space=design.DERIVED["risk_gap"]))
    buttons.set_margin_top(design.VSPACE)
    area = dialog.get_content_area()
    area.set_border_width(0)
    area.add(page)
    return dialog, page, buttons


def answered(dialog, page, first):
    """Show it with the focus on the first button, whose outline shows only once the keyboard is
    used. True when the answer is yes."""
    page.show_all()
    first.grab_focus()
    dialog.set_focus_visible(False)
    ok = dialog.run() == Gtk.ResponseType.OK
    dialog.destroy()
    return ok


def message(owner, text, ask=False):
    """What went wrong, or a question with a plain OK. KLART's own buttons, not GTK's: GTK's words
    follow the language the program started with, and the language can change while it runs."""
    dialog, page, buttons = question(owner, "KLART", None, T(text))
    if not ask:
        add(buttons, box(), True)
        close = add(buttons, mark(Gtk.Button(label=T("Stäng")), "secondary"))
        close.connect("clicked", lambda *_: dialog.response(Gtk.ResponseType.CLOSE))
        return answered(dialog, page, close)
    cancel = add(buttons, mark(Gtk.Button(label=T("Avbryt")), "secondary"))
    add(buttons, box(), True)
    yes = add(buttons, mark(Gtk.Button(label="OK"), "primary"))
    cancel.connect("clicked", lambda *_: dialog.response(Gtk.ResponseType.CANCEL))
    yes.connect("clicked", lambda *_: dialog.response(Gtk.ResponseType.OK))
    return answered(dialog, page, yes)


def confirm(owner, heading, text, action):
    """A question before something that cannot be undone. The heading says what will happen, the
    button says it again in words (Radera för alltid, never OK) in the warning colour, and Avbryt
    has the focus, so Enter or Esc never erases anything by mistake. The two never sit together:
    Avbryt is a quiet outlined button to the left, the warning button alone to the right, with the
    window's width between them (design.DERIVED["risk_gap"] at the least)."""
    dialog, page, buttons = question(owner, T(action), heading, text)
    cancel = add(buttons, mark(Gtk.Button(label=T("Avbryt")), "secondary"))
    add(buttons, box(), True)
    erase = add(buttons, mark(Gtk.Button(label=T(action)), "destructive-action"))
    erase.get_accessible().set_name(T(action) + ". " + T("Det går inte att ångra."))
    cancel.connect("clicked", lambda *_: dialog.response(Gtk.ResponseType.CANCEL))
    erase.connect("clicked", lambda *_: dialog.response(Gtk.ResponseType.OK))
    dialog.set_default_response(Gtk.ResponseType.CANCEL)  # Enter anywhere in the dialog: Avbryt.
    return answered(dialog, page, cancel)


def launch(owner, *args, cwd=None):
    before_start(args[0], P)
    try:
        subprocess.Popen(args, start_new_session=True, cwd=cwd,
                         env={**os.environ, **lang.session_environment(P["language"]), **app_environment(args[0], P)})
    except OSError as err:
        message(owner, str(err))


def launch_context(app):
    before_start(app.get_executable(), P)
    overrides = {**lang.session_environment(P["language"]), **app_environment(app.get_executable(), P)}
    ctx = Gdk.Display.get_default().get_app_launch_context()
    for key, value in overrides.items():
        ctx.setenv(key, value)
    return ctx


def wallpaper():
    """The picture on the desktop now: the pack's for this time of the day, the chosen one or Gryning."""
    found = wallpapers.picture(HERE, P["pack"], P["theme"], P["phase"])
    if found:
        return found
    path = Path(P["wallpaper"])
    return path if path.is_file() else HERE / "gryning.png"


def side_width(roomy=False):
    return design.sidebar(roomy, palette.SANS == palette.MONO)


class SidePanel(Gtk.Box):
    """A side panel exactly $sidebar wide in every window: Utforskaren's places, Inställningar,
    Program, Kortkommandon and the pages in Anteckningar line up, whatever the words in it.
    Long names are shortened with … instead of widening the panel."""

    def __init__(self, cls=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.set_size_request(design.SIDEBAR, -1)
        if cls:
            mark(self, cls)

    # A row of panels asks for the width at a given height (width-for-height), a window for the
    # plain width: both answers are the same. On a sheet (Sheet) the panel grows with its text.
    def do_get_preferred_width(self):
        width = side_width(self.get_toplevel().get_style_context().has_class("roomy"))
        return width, width

    def do_get_preferred_width_for_height(self, _height):
        return self.do_get_preferred_width()


def side_panel(side, win=None):
    """A side panel whose rows scroll, with Kortkommandon, Lås and Ström pinned at its foot:
    always in view, the same in every tab, so the keys can be looked up and the computer locked or
    shut down from Utforskaren. With its window, Kortkommandon opens as a tab beside the others."""
    column = SidePanel()
    # When the rows do not all fit, the last one fades out instead of being cut (klart.css): it
    # shows there is more to scroll to, without a line or a scroll bar.
    mark(add(column, scroll(side), True), "side-rows")
    foot = add(column, box(True, cls="side-foot"))
    add(foot, Gtk.Separator())
    for title, action in (("Kortkommandon", "shortcuts"), ("Lås", "lock"), ("Ström …", "power")):
        if action == "shortcuts" and win is not None:
            add(foot, button(title, lambda: win.link("keys"), side=True))
        else:
            add(foot, button(title, lambda a=action: spawn(["klart", a]), side=True))
    return column


def side_places(side, go):
    """The places in a side panel: words alone, on the line where Hem's symbol begins. Hem has the only
    symbol: the way back is found without reading, and the other names are read in peace. Returns
    {folder: its row}."""
    return {folder: add(side, button(title, lambda p=folder: go(p), side=True, icon="home" if folder == HOME else None))
            for title, folder in places()}


def spawn(argv):
    try:
        subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL)
    except OSError:
        pass


def place_titles():
    """{folder: title} for Hem and the folders everyone has, in the interface language. The same
    words in the side panel, on the cards, in the breadcrumbs and on the tab, whatever the folder
    is called on disk (Hämtningar is Hämtade filer, and Downloads in English)."""
    return {path: title for title, path in places()}


def places():
    """The side panel's places, as in the next-level mockup: Hem, Dokument, Bilder, Projekt, Spel,
    Hämtade filer, then Musik and Video when they exist."""
    yield T("Hem"), HOME

    def special(key):
        path = GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + key))
        return Path(path) if path and Path(path) != HOME and Path(path).is_dir() else None
    for name, key in (("Dokument", "DOCUMENTS"), ("Bilder", "PICTURES")):
        if special(key):
            yield T(name), special(key)
    for name, folders in (("Projekt", ("Projekt", "Projects")), ("Spel", ("Spel", "Games"))):
        found = next((HOME / f for f in folders if (HOME / f).is_dir()), None)
        if found:
            yield T(name), found
    for name, key in (("Hämtade filer", "DOWNLOAD"), ("Musik", "MUSIC"), ("Video", "VIDEOS")):
        if special(key):
            yield T(name), special(key)

