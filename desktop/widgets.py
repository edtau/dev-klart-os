"""Shared GTK helpers, preferences and style for the KLART workspace windows."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess

os.environ["GTK_CSD"] = "0"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Pango
# GTK 3 takes the Wayland app id from the program name, which would be "ui.py".
# Focus mode groups windows by app id, so every KLART window shares this one.
GLib.set_prgname("se.klart.Workspace")
from model import Preferences, app_environment

HERE = Path(__file__).resolve().parent
HOME = Path.home()
POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="klart")
PREFS = Preferences(Path(GLib.get_user_config_dir()) / "klart/preferences.json")
P = PREFS.values
CSS = Gtk.CssProvider()
LIGHT = "#ffffff #202a30 #dce1e3 #52616b #f6f8f8 #edf0f1 #dfeaed #274e5b #627179 #376472"
DARK = "#1c2226 #ecf0f1 #384349 #b3c0c6 #222b30 #182025 #344a52 #b9dbe4 #a6b3b8 #97c5d1"


def style():
    colors = zip("paper ink line muted panel tabs sel accent dim mark".split(),
                 (DARK if P["dark"] else LIGHT).split())
    data = "".join(f"@define-color {key} {value};\n" for key, value in colors)
    CSS.load_from_data((data + "@define-color nav #304e58;\n" + (HERE / "klart.css").read_text()).encode())
    Gtk.Settings.get_default().set_property("gtk-enable-animations", P["motion"])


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

