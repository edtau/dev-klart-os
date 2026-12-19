"""Alt + Tab with pictures, and Super + 1–9, for Labwc through libxfce4windowing.

windows.py decides the order and thumbs.py which pictures may exist. This module draws the
switcher as a layer surface above everything and leaves the windows themselves alone:
no window is moved, resized or hidden by switching.

Labwc keeps Alt + Tab as its own key binding while the switcher is open, so each further Tab
arrives as another "switch" request. The switcher watches the Alt key and switches when it
is released. A quick press therefore goes straight to the previous window.
"""
import subprocess
import sys
import time

import gi
# widgets first: it selects GTK 3 before gi loads it.
from widgets import P, add, box, label, mark, run_async
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
from model import shelf_title
from thumbs import WIDTH, Pictures, allowed, grim_args, region
from windows import Order, app_id, normal

SETTLE_MS = 700  # Picture the window in use once it has drawn itself.
POLL_MS = 40  # How often the switcher checks whether Alt is still held.
NO_FOCUS_S = 0.6  # Without keyboard focus by then, behave like a quick press.
PER_ROW = 5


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


class Switcher:
    def __init__(self):
        gi.require_version("Libxfce4windowing", "0.0")
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import Libxfce4windowing as Xfw, GtkLayerShell as Layer
        self.layer = Layer
        self.screen = Xfw.Screen.get_default()
        self.order = Order(self.activate)
        self.pictures = Pictures(self.grab_sync, allowed(P))
        self.settle = self.poll = 0
        self.focused, self.opened_at = False, 0.0
        self.choices, self.selected = [], 0
        self.panel = Gtk.Window()
        mark(self.panel, "switcher")
        self.panel.set_visual(self.panel.get_screen().get_rgba_visual())
        Layer.init_for_window(self.panel)
        Layer.set_namespace(self.panel, "klart-switcher")
        Layer.set_layer(self.panel, Layer.Layer.OVERLAY)
        Layer.set_keyboard_mode(self.panel, Layer.KeyboardMode.EXCLUSIVE)
        self.grid = Gtk.FlowBox(max_children_per_line=PER_ROW, min_children_per_line=1,
                                selection_mode=Gtk.SelectionMode.NONE, homogeneous=True)
        self.grid.set_column_spacing(12)
        self.grid.set_row_spacing(12)
        frame = box(True, 0)
        mark(frame, "frame")
        add(frame, self.grid)
        self.panel.add(frame)
        self.panel.connect("key-press-event", self.key)
        self.panel.connect("focus-in-event", self.got_focus)
        self.panel.connect("key-release-event", self.release)
        self.screen.connect("window-opened", self.opened)
        self.screen.connect("window-closed", self.closed)
        self.screen.connect("active-window-changed", self.active_changed)
        for w in self.screen.get_windows():
            self.order.opened(w)
        self.active_changed()

    # ------------------------------------------------------------ windows
    def windows(self):
        return list(self.screen.get_windows())

    def activate(self, window):
        if window in self.windows():
            seats = self.screen.get_seats()
            if seats:
                window.activate(seats[0], Gtk.get_current_event_time())

    def opened(self, _screen, window):
        self.order.opened(window)

    def closed(self, _screen, window):
        self.pictures.drop(window)
        self.order.closed(window, self.windows())

    def front(self):
        window = self.screen.get_active_window()
        if window is None or window.is_minimized() or not normal(window):
            return None
        return window

    def active_changed(self, *_):
        window = self.front()
        if window is None:
            return
        self.order.front(window)
        if self.settle:
            GLib.source_remove(self.settle)
        self.settle = GLib.timeout_add(SETTLE_MS, self.settled, window)

    # ------------------------------------------------------------ pictures
    def area(self, window):
        """Labwc 0.8 cannot copy one window, so the picture is the screen with the window in front."""
        geometry = None
        try:
            monitors = window.get_monitors() or []
            gdk = monitors[0].get_gdk_monitor() if monitors else None
            geometry = gdk.get_geometry() if gdk else None
        except (AttributeError, IndexError, TypeError):
            geometry = None
        if geometry is None:
            monitor = self.panel.get_display().get_monitor(0)
            if monitor is None:
                raise OSError("no monitor")
            geometry = monitor.get_geometry()
        return region((geometry.x, geometry.y, geometry.width, geometry.height))

    def grab_sync(self, window):
        return picture_from_ppm(run_grim(grim_args(self.area(window))))

    def capture(self):
        """Before switching away. Synchronous, so nothing covers the window yet."""
        window = self.front()
        if window is not None and not self.panel.get_visible():
            self.pictures.take(window)

    def settled(self, window):
        self.settle = 0
        if self.front() is not window or self.panel.get_visible() or not self.pictures.allowed(app_id(window)):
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
        run_async(lambda: run_grim(args), store, lambda _err: None)
        return False

    def forget(self):
        self.pictures.forget()
        if self.panel.get_visible():
            self.draw()

    # ------------------------------------------------------------ switching
    def number(self, n):
        """Super + n: the window that opened as number n."""
        self.cancel()
        target = self.order.number(self.windows(), n)
        if target is None or target is self.front():
            return target
        self.capture()
        return self.order.show(target)

    def switch(self, step):
        """Alt + Tab, or Alt + Shift + Tab with step -1. Moves the selection while open."""
        if self.panel.get_visible():
            self.move(step)
            return
        windows = self.windows()
        listed = self.order.used(windows)
        if not listed:
            return
        if len(listed) == 1:
            self.order.show(listed[0])
            return
        self.capture()
        self.choices = listed
        self.selected = self.order.start(windows, step)
        self.draw()
        self.focused, self.opened_at = False, time.monotonic()
        self.panel.show_all()
        if self.poll:
            GLib.source_remove(self.poll)
        self.poll = GLib.timeout_add(POLL_MS, self.watch_alt)

    def move(self, step):
        if self.choices:
            self.selected = (self.selected + step) % len(self.choices)
            self.highlight()

    def commit(self):
        target = self.choices[self.selected] if self.choices else None
        self.cancel()
        if target is not None and target in self.windows():
            self.order.show(target)
        return target

    def cancel(self):
        if self.poll:
            GLib.source_remove(self.poll)
            self.poll = 0
        self.panel.hide()
        self.choices = []

    def alt_held(self):
        display = self.panel.get_display()
        keymap = Gdk.Keymap.get_for_display(display)
        return bool(keymap.get_modifier_state() & Gdk.ModifierType.MOD1_MASK)

    def got_focus(self, *_):
        self.focused = True
        return False

    def watch_alt(self):
        # Labwc sends the modifier state when the switcher takes the keyboard, so a quick
        # press that released Alt before the switcher appeared is caught here too.
        if not self.panel.get_visible():
            self.poll = 0
            return False
        # Only trust the state once the switcher has the keyboard; before that GTK may
        # still hold the state from the last time one of its windows had focus. Without
        # focus at all, act like a quick press rather than leaving the switcher open.
        focused = self.focused or self.panel.has_toplevel_focus()
        held = focused and self.alt_held()
        waited = time.monotonic() - self.opened_at
        if (focused and not held) or (not focused and waited > NO_FOCUS_S):
            print(f"KLART switcher: switched after {waited * 1000:.0f} ms, keyboard focus {focused}",
                  file=sys.stderr, flush=True)
            self.poll = 0
            self.commit()
            return False
        return True

    def key(self, _widget, event):
        name = Gdk.keyval_name(event.keyval) or ""
        if name == "Escape":
            self.cancel()
        elif name in ("Return", "KP_Enter", "space"):
            self.commit()
        elif name in ("Right", "Down", "Tab"):
            self.move(1)
        elif name in ("Left", "Up", "ISO_Left_Tab"):
            self.move(-1)
        elif name.isdigit() and name != "0":
            numbers = {n: w for w, n in self.order.numbered(self.windows()).items()}
            if int(name) in numbers and numbers[int(name)] in self.choices:
                self.selected = self.choices.index(numbers[int(name)])
                self.commit()
        return True

    def release(self, _widget, event):
        if Gdk.keyval_name(event.keyval) in ("Alt_L", "Alt_R", "Meta_L", "Meta_R"):
            self.commit()
        return True

    # ------------------------------------------------------------ drawing
    def highlight(self):
        for index, child in enumerate(self.grid.get_children()):
            mark(child.get_child(), "current", index == self.selected)

    def draw(self):
        for child in self.grid.get_children():
            child.destroy()
        numbers = self.order.numbered(self.windows())
        for index, w in enumerate(self.choices):
            title = shelf_title(w.get_name(), index, P["titles"])
            tile = Gtk.Button()
            mark(tile, "tile")
            inner = box(True, 6)
            picture = self.pictures.get(w)
            if picture is not None:
                add(inner, Gtk.Image.new_from_pixbuf(picture))
            else:
                blank = add(inner, Gtk.Box())
                mark(blank, "blank")
                blank.set_size_request(WIDTH, WIDTH * 9 // 16)
            add(inner, label(title, limit=26))
            hint = []
            if w in numbers:
                hint.append(f"Super + {numbers[w]}")
            if w.is_minimized():
                hint.append("minimerat")
            add(inner, label("  ·  ".join(hint), "small"))
            tile.add(inner)
            tile.get_accessible().set_name(title)
            tile.connect("clicked", lambda _b, i=index: self.pick(i))
            self.grid.add(tile)
        self.grid.show_all()
        self.highlight()

    def pick(self, index):
        self.selected = index
        self.commit()
