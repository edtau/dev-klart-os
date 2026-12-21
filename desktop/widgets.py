"""Shared GTK helpers, preferences and style for the KLART workspace windows."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess

os.environ["GTK_CSD"] = "0"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib, Pango
# GTK 3 takes the Wayland app id from the program name, which would be "ui.py".
# Focus mode groups windows by app id, so every KLART window shares this one.
GLib.set_prgname("se.klart.Workspace")
from model import Preferences, app_environment
import palette

HERE = Path(__file__).resolve().parent
HOME = Path.home()
POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="klart")
PREFS = Preferences(Path(GLib.get_user_config_dir()) / "klart/preferences.json")
P = PREFS.values
CSS = Gtk.CssProvider()


_TINT = {}
TINT_FILE = Path(GLib.get_user_cache_dir()) / "klart/tint"


def wallpaper_tint():
    """Average colour of the wallpaper, or None when the setting is off. Read once per picture."""
    if not P["tint"]:
        _TINT.clear()
        try:
            TINT_FILE.unlink()
        except OSError:
            pass
        return None
    if P["flat"]:
        _TINT.clear()
        _TINT[("flat",)] = palette.FLAT
        try:
            TINT_FILE.parent.mkdir(parents=True, exist_ok=True)
            TINT_FILE.write_text(palette.FLAT)
        except OSError:
            pass
        return palette.FLAT
    path = wallpaper()
    try:
        key = (str(path), path.stat().st_mtime_ns)
    except OSError:
        return None
    if key not in _TINT:
        _TINT.clear()
        try:
            small = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 32, 18, False)
            n, stride, raw = small.get_n_channels(), small.get_rowstride(), small.get_pixels()
            rows = b"".join(raw[y * stride:y * stride + small.get_width() * n] for y in range(small.get_height()))
            _TINT[key] = palette.average(rows, n)
        except GLib.Error:
            _TINT[key] = None
        # Search (fuzzel, started by the klart command) reads the same hint from here.
        try:
            TINT_FILE.parent.mkdir(parents=True, exist_ok=True)
            TINT_FILE.write_text(_TINT[key] or "")
        except OSError:
            pass
    return _TINT[key]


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
        self.label.set_text(text)
        self.bar.set_visible(bool(text))

    def get_text(self):
        return self.label.get_text()

    def set_tooltip_text(self, text):
        self.label.set_tooltip_text(text)


def style():
    data = "".join(f"@define-color {key} {value};\n" for key, value in colors().items())
    CSS.load_from_data((data + f"@define-color nav {palette.NAV};\n" + (HERE / "klart.css").read_text()).encode())
    Gtk.Settings.get_default().set_property("gtk-enable-animations", P["motion"])


_WATCH = []


def follow(changed):
    """For KLART's own programs: switch light and dark when the desktop does.

    The workspace writes the preferences file; this reads it again and restyles. changed()
    runs after the CSS, for colours a program sets in code (text tags).
    """
    monitor = Gio.File.new_for_path(str(PREFS.path)).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)

    def reload(*_):
        dark = P["dark"]
        PREFS.reload()
        if P["dark"] != dark:
            style()
            changed()
    monitor.connect("changed", reload)
    _WATCH.append(monitor)  # Kept alive as long as the program runs.
    return monitor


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


def label(text, cls=None, limit=None):
    item = Gtk.Label(label=text, xalign=0)
    if limit:
        item.set_ellipsize(Pango.EllipsizeMode.END)
        item.set_max_width_chars(limit)
    return mark(item, cls) if cls else item


def button(title, action, *, glyph=None, side=False):
    b = Gtk.Button()
    if side:
        b.add(label(title))
    else:
        b.set_label(glyph or title)
    b.get_accessible().set_name(title)
    if glyph:
        mark(b, "flat")
        mark(b, "glyph")
        b.set_tooltip_text(title)
    b.connect("clicked", lambda *_: action())
    return b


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


def message(owner, text, ask=False):
    dialog = Gtk.MessageDialog(transient_for=owner, modal=True, destroy_with_parent=True,
        message_type=Gtk.MessageType.QUESTION if ask else Gtk.MessageType.ERROR,
        buttons=Gtk.ButtonsType.OK_CANCEL if ask else Gtk.ButtonsType.CLOSE, text=text)
    ok = dialog.run() == Gtk.ResponseType.OK
    dialog.destroy()
    return ok


def launch(owner, *args):
    try:
        subprocess.Popen(args, start_new_session=True, env={**os.environ, **app_environment(args[0], P)})
    except OSError as err:
        message(owner, str(err))


def launch_context(app):
    overrides = app_environment(app.get_executable(), P)
    if not overrides:
        return None
    ctx = Gdk.Display.get_default().get_app_launch_context()
    for key, value in overrides.items():
        ctx.setenv(key, value)
    return ctx


def wallpaper():
    path = Path(P["wallpaper"])
    return path if path.is_file() else HERE / "gryning.png"


def places():
    yield "Hem", HOME
    for name, key in (("Dokument", "DOCUMENTS"), ("Bilder", "PICTURES"),
                      ("Hämtade filer", "DOWNLOAD"), ("Musik", "MUSIC"), ("Video", "VIDEOS")):
        path = GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + key))
        if path and Path(path) != HOME and Path(path).is_dir():
            yield name, Path(path)

