"""The shelf: minimized windows as pictures in a column beside the program in front.

Focus mode is KLART's only window mode. focus.py decides what goes to the shelf and
thumbs.py which pictures may exist. This module connects them to Labwc through
libxfce4windowing and draws the column as a layer surface that reserves its own space.
"""
import subprocess

# widgets first: it selects GTK 3 before gi loads it.
from widgets import P, add, box, label, mark, run_async
import gi
from gi.repository import Gtk, GLib, GdkPixbuf
from focus import Focus, app_id, normal
from model import shelf_title
from thumbs import WIDTH, Pictures, allowed, grim_args, region

MARGIN = 18
SETTLE_MS = 700  # Picture the window in front once it has drawn itself.


def picture_from_ppm(data):
    loader = GdkPixbuf.PixbufLoader.new_with_type("pnm")
    try:
        loader.write(data)
        loader.close()
    except GLib.Error as err:
        raise OSError(err.message) from None
    pixbuf = loader.get_pixbuf()
    if pixbuf is None:
        raise OSError("grim gave no picture")
    if pixbuf.get_width() > WIDTH:
        height = max(1, round(pixbuf.get_height() * WIDTH / pixbuf.get_width()))
        pixbuf = pixbuf.scale_simple(WIDTH, height, GdkPixbuf.InterpType.BILINEAR)
    return pixbuf


def run_grim(args):
    try:
        done = subprocess.run(args, capture_output=True, timeout=3, check=True)
    except subprocess.CalledProcessError as err:
        raise OSError(f"grim stopped with {err.returncode}") from None
    except subprocess.TimeoutExpired:
        raise OSError("grim did not answer") from None
    return done.stdout


class Shelf:
    """change(**prefs) is Session.change, used by the shelf's own menu."""

    def __init__(self, change):
        gi.require_version("Libxfce4windowing", "0.0")
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import Libxfce4windowing as Xfw, GtkLayerShell as Layer
        self.layer, self.change = Layer, change
        self.screen = Xfw.Screen.get_default()
        self.focus = Focus(self.activate)
        self.pictures = Pictures(self.grab_sync, allowed(P))
        self.pending = False
        self.settle = 0
        self.shelf = Gtk.Window()
        mark(self.shelf, "shelf")
        self.shelf.set_visual(self.shelf.get_screen().get_rgba_visual())
        Layer.init_for_window(self.shelf)
        Layer.set_namespace(self.shelf, "klart")
        Layer.set_layer(self.shelf, Layer.Layer.BOTTOM)
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM):
            Layer.set_anchor(self.shelf, edge, True)
        Layer.set_margin(self.shelf, Layer.Edge.TOP, MARGIN)
        Layer.set_margin(self.shelf, Layer.Edge.BOTTOM, MARGIN)
        for edge in (Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_margin(self.shelf, edge, MARGIN)
        self.items = box(space=9)
        self.items.set_valign(Gtk.Align.START)
        self.shelf.add(self.items)
        self.shelf.connect("size-allocate", self.reserve)
        self.screen.connect("window-opened", self.opened)
        self.screen.connect("window-closed", self.closed)
        self.screen.connect("active-window-changed", self.active_changed)
        for w in self.screen.get_windows():
            self.track(w)
        self.active_changed()

    # ------------------------------------------------------------ windows
    def windows(self):
        return list(self.screen.get_windows())

    def activate(self, window):
        if window in self.windows():
            seats = self.screen.get_seats()
            if seats:
                window.activate(seats[0], Gtk.get_current_event_time())

    def track(self, window):
        window.connect("state-changed", self.queue)
        window.connect("name-changed", self.queue)

    def opened(self, _screen, window):
        self.track(window)
        self.focus.opened(window)
        self.queue()

    def closed(self, _screen, window):
        self.pictures.drop(window)
        self.focus.closed(window, self.windows())
        self.queue()

    def front(self):
        window = self.screen.get_active_window()
        if window is None or window.is_minimized() or not normal(window):
            return None
        return window

    def active_changed(self, *_):
        window = self.front()
        if window is not None:
            self.focus.front(window, self.windows())
            if self.settle:
                GLib.source_remove(self.settle)
            self.settle = GLib.timeout_add(SETTLE_MS, self.settled, window)
        self.queue()

    # ------------------------------------------------------------ pictures
    def area(self, window):
        geometry = None
        try:
            monitors = window.get_monitors() or []
            gdk = monitors[0].get_gdk_monitor() if monitors else None
            geometry = gdk.get_geometry() if gdk else None
        except (AttributeError, IndexError, TypeError):
            geometry = None
        if geometry is None:
            monitor = self.shelf.get_display().get_monitor(0)
            if monitor is None:
                raise OSError("no monitor")
            geometry = monitor.get_geometry()
        reserved = self.shelf.get_allocated_width() + 2 * MARGIN if self.shelf.get_visible() else 0
        return region((geometry.x, geometry.y, geometry.width, geometry.height), reserved, P["right"])

    def grab_sync(self, window):
        return picture_from_ppm(run_grim(grim_args(self.area(window))))

    def capture(self):
        """Before KLART switches away from the window in front. Synchronous, so it wins the race."""
        window = self.front()
        if window is not None:
            self.pictures.take(window)

    def settled(self, window):
        self.settle = 0
        if self.front() is not window or not self.pictures.allowed(app_id(window)):
            return False
        try:
            args = grim_args(self.area(window))
        except (OSError, ValueError):
            return False

        def store(data):
            if window in self.windows():
                try:
                    self.pictures.store[window] = picture_from_ppm(data)
                except OSError:
                    pass
                self.queue()
        run_async(lambda: run_grim(args), store, lambda _err: None)
        return False

    def forget(self):
        self.pictures.forget()
        self.queue()

    # ------------------------------------------------------------ switching
    def restore(self, window):
        self.capture()
        self.focus.restore(window)

    def cycle(self, step):
        self.capture()
        return self.focus.cycle(self.windows(), step)

    # ------------------------------------------------------------ drawing
    def queue(self, *_):
        if not self.pending:
            self.pending = True
            GLib.idle_add(self.redraw)

    def reserve(self, _widget, area):
        zone = area.width + MARGIN if self.shelf.get_visible() else 0
        self.layer.set_exclusive_zone(self.shelf, zone)

    def menu(self, button, event, window):
        if event.button != 3:
            return False
        app = app_id(window)
        if not app:
            return False
        menu = Gtk.Menu()
        menu.attach_to_widget(button, None)
        private = app in P["private_apps"]
        entry = Gtk.MenuItem(label=("Visa bild igen för " if private else "Visa aldrig bild för ") + app)
        others = [a for a in P["private_apps"] if a != app]
        entry.connect("activate", lambda *_: self.change(private_apps=others if private else [*others, app]))
        menu.append(entry)
        menu.show_all()
        menu.popup_at_pointer(event)
        return True

    def redraw(self):
        self.pending = False
        L = self.layer
        L.set_anchor(self.shelf, L.Edge.LEFT, not P["right"])
        L.set_anchor(self.shelf, L.Edge.RIGHT, P["right"])
        for column in self.items.get_children():
            column.destroy()
        windows = self.windows()
        self.pictures.keep(windows)
        waiting = self.focus.waiting(windows)
        if not waiting:
            L.set_exclusive_zone(self.shelf, 0)
            self.shelf.hide()
            return False
        monitor = self.shelf.get_display().get_monitor(0)
        height = monitor.get_geometry().height - 2 * MARGIN if monitor else 600
        used, column = height, None
        for index, w in enumerate(waiting):
            title = shelf_title(w.get_name(), index, P["titles"])
            picture = self.pictures.get(w)
            need = (picture.get_height() + 40 if picture else 44) + 9
            if column is None or used + need > height:
                column, used = add(self.items, box(True, 9)), 0
            used += need
            b = add(column, Gtk.Button())
            inner = box(True, 6)
            if picture is not None:
                add(inner, Gtk.Image.new_from_pixbuf(picture))
                mark(b, "thumb")
            text = add(inner, label(title, limit=24))
            text.set_width_chars(22 if P["titles"] or picture is not None else 12)
            b.add(inner)
            # Avoid layer-shell tooltips surviving their surface on restore.
            b.get_accessible().set_name(title)
            b.connect("clicked", lambda _b, window=w: self.restore(window))
            b.connect("button-press-event", lambda button, event, window=w: self.menu(button, event, window))
        self.shelf.show_all()
        self.shelf.resize(1, 1)
        return False
