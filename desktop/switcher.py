"""Alt + Tab with pictures, and Super + 1–9, for Labwc through libxfce4windowing.

windows.py decides the order and thumbs.py which pictures may exist. This module draws a row
of pictures above everything and never moves, resizes or hides a window. It closes the ones it is
asked to: × on a picture, a click with the middle button or Delete for one, Stäng alla or
Shift + Delete for all in the row. Closing asks the window, as its own × does, so a program with
something to save asks first.

Labwc keeps Alt + Tab as its own key binding and sends every press here over D-Bus. The row
takes the keyboard while it is shown, so it sees Alt being released: the marked window comes
forward then, as in Windows. Escape keeps the window you were in. If the row never gets the
keyboard, each press switches at once instead and the row goes away by itself.
"""
import subprocess

import gi
# widgets first: it selects GTK 3 before gi loads it.
from widgets import POOL, P, T, add, button, glass, box, label, mark, run_async
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
from leave import Leave
from model import shelf_title
from thumbs import WIDTH, Pictures, allowed, grim_args, region
from windows import Order, app_id, attempt, normal, without

SETTLE_MS = 700  # Picture the window in use once it has drawn itself.
SHOW_MS = 1100  # Without the keyboard, the row stays this long after the last press.
WATCH_MS = 40   # How often the row looks at the Alt key while it has the keyboard.
ACTIVATE_MS = 60  # After the row has let go of the keyboard.
FOCUS_MS = 600  # The row must have the keyboard by then, or it falls back to switching at once.
ALT_KEYS = (Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_Meta_L, Gdk.KEY_Meta_R, Gdk.KEY_ISO_Level3_Shift)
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
        self.choices, self.selected, self.started, self.direct = [], 0, 0, False
        self.shut, self.leaving = False, []  # A window closed in this round, and those Stäng alla waits for.
        self.panel = Gtk.Window()
        mark(self.panel, "switcher")
        self.panel.set_visual(self.panel.get_screen().get_rgba_visual())
        glass(self.panel)
        Layer.init_for_window(self.panel)
        Layer.set_namespace(self.panel, "klart-switcher")
        Layer.set_layer(self.panel, Layer.Layer.OVERLAY)
        # The keyboard only while the row is shown, to see Alt released. Never otherwise.
        Layer.set_keyboard_mode(self.panel, Layer.KeyboardMode.NONE)
        self.panel.connect("key-release-event", self.key_up)
        self.panel.connect("key-press-event", self.key_down)
        self.grid = box(True, 12)  # Rows of up to PER_ROW pictures, left to right.
        frame = box(True, 0)
        mark(frame, "frame")
        add(frame, self.grid)
        foot = add(frame, box())
        add(foot, box(), True)
        self.every = add(foot, mark(button("Stäng alla", self.close_all), "every"))
        self.every.set_can_focus(False)  # The keyboard stays with the pictures.
        self.panel.add(frame)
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
        if window in self.leaving or self.choices:  # No other window comes forward by itself meanwhile.
            self.order.closed(window, ())
        else:
            self.order.closed(window, self.windows())
        if window in self.choices:
            self.shut = True
            self.choices, self.selected = without(self.choices, self.selected, window)
            if self.choices:
                self.draw()
                self.panel.resize(1, 1)
            else:
                self.finish(False)

    # ------------------------------------------------------------ closing
    def close(self, window):
        """Asked, as with its own ×. It leaves the row once it has closed (closed)."""
        attempt(window.close, Gtk.get_current_event_time())

    def close_all(self):
        """Every window in the row. One that stays, most often to ask whether to save, comes forward."""
        self.leaving, self.shut = list(self.choices), False
        self.finish(False)

        def left():
            return [w for w in self.leaving if w in self.windows()]

        def done(window=None):
            self.leaving = []
            if window is not None:
                self.order.show(window)
        Leave(left, self.close, done, done, GLib.timeout_add).start()

    def front(self):
        window = self.screen.get_active_window()
        if window is None or window.is_minimized() or not normal(window):
            return None
        return window

    def fills(self):
        """A window in full screen, which hides everything else: a film, a game, a presentation."""
        window = self.screen.get_active_window()
        return window is not None and window.is_fullscreen()

    def active_changed(self, *_):
        window = self.front()
        if window is None or self.choices:  # During a round of Alt + Tab the order stays put.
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
        if window is not None and not self.choices:
            self.pictures.take(window)

    def capture_soon(self):
        """capture(), with grim running beside the caller, who builds a window meanwhile. Returns
        finish(), which stores the picture: call it before the new window is shown."""
        window = self.front()
        if window is None or self.choices:
            return lambda: None
        if not self.pictures.allowed(app_id(window)):
            self.pictures.drop(window)
            return lambda: None
        try:
            future = POOL.submit(run_grim, grim_args(self.area(window)))
        except (OSError, ValueError):
            return lambda: None

        def finish():
            try:
                data = future.result(timeout=3)
            except Exception:  # grim failed or did not answer: the old picture stays.
                return
            if window in self.windows():
                try:
                    self.pictures.store[window] = picture_from_ppm(data)
                except OSError:
                    pass
        return finish

    def settled(self, window):
        self.settle = 0
        if self.front() is not window or self.choices or not self.pictures.allowed(app_id(window)):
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
        if self.choices:
            self.draw()

    # ------------------------------------------------------------ switching
    def number(self, n):
        """Super + n: the window that opened as number n."""
        self.finish(False)
        target = self.order.number(self.windows(), n)
        if target is None or target is self.front():
            return target
        self.capture()
        return self.order.show(target)

    def go(self, window):
        """A window chosen in Sök, whose panel has just closed: a picture of the one in front, and then
        forward, once the compositor has taken the keyboard back from the panel."""
        if window is self.front():
            return
        finish = self.capture_soon()

        def bring():
            finish()
            return self.bring(window)
        GLib.timeout_add(ACTIVATE_MS, bring)

    def held(self):
        """Is Alt still down? Only true once the row has the keyboard, so it is up to date."""
        if not self.panel.is_active():
            return None
        keymap = Gdk.Keymap.get_for_display(self.panel.get_display())
        return bool(keymap.get_modifier_state() & Gdk.ModifierType.MOD1_MASK)

    def switch(self, step):
        """Alt + Tab, or Alt + Shift + Tab with step -1: mark the next window in the row.

        The window comes forward when Alt is released. A quick press and release does the
        same at once, so Alt + Tab tapped is still "back to the previous window".
        """
        if self.choices:
            self.selected = (self.selected + step) % len(self.choices)
            if self.direct:
                self.bring_now(self.choices[self.selected])
                if self.poll:
                    GLib.source_remove(self.poll)
                self.poll = GLib.timeout_add(SHOW_MS, self.finish)
        else:
            windows = self.windows()
            listed = self.order.used(windows)
            if not listed:
                return None
            self.capture()
            self.choices = listed
            self.selected = self.order.start(windows, step)
            self.direct = False
            self.started = GLib.get_monotonic_time()
            if len(listed) > 1:
                self.draw()
                self.panel.resize(1, 1)  # Shrink to the pictures after a round with more windows.
                self.layer.set_keyboard_mode(self.panel, self.layer.KeyboardMode.EXCLUSIVE)
                self.panel.show_all()
            if self.poll:
                GLib.source_remove(self.poll)
            self.poll = GLib.timeout_add(WATCH_MS, self.watch)
        self.highlight()
        return self.choices[self.selected] if self.choices else None

    def watch(self):
        """Every WATCH_MS while the row is up: Alt released means choose."""
        if not self.choices:
            self.poll = 0
            return False
        if self.direct:
            return True
        down = self.held()
        if down is False:
            self.poll = 0
            self.finish(True)
            return False
        if down is None and (GLib.get_monotonic_time() - self.started) / 1000 > FOCUS_MS:
            # No keyboard for the row (a slow computer, or the compositor said no): give up the
            # keyboard first, then switch at once and let the row fade, as before.
            self.direct = True
            self.layer.set_keyboard_mode(self.panel, self.layer.KeyboardMode.NONE)
            self.panel.get_display().flush()
            GLib.timeout_add(ACTIVATE_MS, self.bring_now, self.choices[self.selected])
            self.poll = GLib.timeout_add(SHOW_MS, self.finish)
            return False
        return True

    def key_up(self, _panel, event):
        if self.choices and event.keyval in ALT_KEYS:
            self.finish(True)
        return True

    def key_down(self, _panel, event):
        if not self.choices:
            return False
        key = event.keyval
        if key == Gdk.KEY_Escape:
            self.finish(False)
        elif key in (Gdk.KEY_Right, Gdk.KEY_Down, Gdk.KEY_Tab):
            self.switch(1)
        elif key in (Gdk.KEY_Left, Gdk.KEY_Up, Gdk.KEY_ISO_Left_Tab):
            self.switch(-1)
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            self.finish(True)
        elif key in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete):
            if event.state & Gdk.ModifierType.SHIFT_MASK:
                self.close_all()
            else:
                self.close(self.choices[self.selected])
        return True

    def finish(self, choose=True):
        """End a round of Alt + Tab. choose: bring the marked window forward."""
        if self.poll:
            GLib.source_remove(self.poll)
            self.poll = 0
        chosen = self.choices[self.selected] if self.choices else None
        if self.shut and not choose:  # Esc: the window you were in, or the latest one if that was closed.
            chosen, choose = next(iter(self.order.used(self.windows())), None), True
        self.shut = False
        direct, self.choices, self.direct = self.direct, [], False
        self.layer.set_keyboard_mode(self.panel, self.layer.KeyboardMode.NONE)
        self.panel.hide()
        if chosen is not None and (choose or direct):
            self.order.front(chosen)
            if not direct:
                # Let the compositor drop the row's keyboard first. Otherwise Labwc hands the
                # keyboard back to the window that had it, on top of the chosen one.
                self.panel.get_display().flush()
                GLib.timeout_add(ACTIVATE_MS, self.bring, chosen)
        return False

    def bring_now(self, chosen):
        """The fallback while the row is still up: switch without waiting for Alt."""
        if self.choices and chosen in self.windows():
            self.order.show(chosen)
        return False

    def bring(self, chosen):
        if not self.choices and chosen in self.windows():
            self.order.show(chosen)
        return False

    def pick(self, index):
        """A click on a picture."""
        if self.choices and 0 <= index < len(self.choices):
            self.selected = index
        self.finish(True)

    # ------------------------------------------------------------ drawing
    def tiles(self):
        return [place.get_child() for row in self.grid.get_children() for place in row.get_children()]

    def highlight(self):
        for index, tile in enumerate(self.tiles()):
            mark(tile, "current", index == self.selected)
            mark(tile.get_parent(), "current", index == self.selected)

    def draw(self):
        for row in self.grid.get_children():
            row.destroy()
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
            tile.connect("button-press-event", lambda _b, event, window=w: event.button == 2 and (self.close(window) or True))
            # × in the corner, seen on the marked picture and on the one under the pointer.
            place = Gtk.Overlay()
            place.add(tile)
            shut = mark(button(T("Stäng {name}", name=title), lambda window=w: self.close(window), glyph="×", raw=True), "shut")
            shut.set_can_focus(False)
            shut.set_halign(Gtk.Align.END)
            shut.set_valign(Gtk.Align.START)
            place.add_overlay(shut)
            for signal, near in (("enter-notify-event", True), ("leave-notify-event", False)):
                tile.connect(signal, lambda _t, _e, p=place, on=near: mark(p, "near", on) and False)
            if index % PER_ROW == 0:
                row = add(self.grid, box(False, 12))
            add(row, place)
        self.grid.show_all()
        self.highlight()

