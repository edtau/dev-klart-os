"""Klart: on an empty desktop you just begin to write (stillpage.Begun).

While no window is open the desktop itself has the keyboard, through a surface of a single point that is not
seen. A letter begins a page. Every other key does what it always does: KLART's own, with Super, never come
here, and keys alone such as Esc or Enter do nothing. A window, a menu or Sök takes the keyboard back at once.
"""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import P
import gi
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell as Layer  # noqa: E402
from windows import normal  # noqa: E402

SOON_MS = 150  # A window may be on its way: a program that closes one to open another.


def begins(event):
    """The letter a key writes, or nothing. Not with Ctrl, Alt or Super held, and never a space."""
    held = event.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK)
    letter = Gdk.keyval_to_unicode(event.keyval)
    return chr(letter) if not held and letter > 32 and chr(letter).isprintable() else ""


class Blank:
    def __init__(self, app):
        self.app, self.soon, self.typed, self.page, self.surface = app, 0, "", None, None
        app.desktop.screen.connect("window-opened", lambda *_: self.look())  # At once: it is to have the keyboard.
        for signal in ("window-closed", "active-window-changed"):
            app.desktop.screen.connect(signal, self.look_soon)
        if app.backdrop:
            app.backdrop.quiet = self.quiet
        self.look_soon()

    def quiet(self, back):
        """The desktop's own menu is to have the keyboard. Or back: it has closed, or the pointer came to the
        desktop again, as it does when the lock has gone."""
        if not back:
            self.listen(False)
        elif self.surface and self.surface.get_visible() and not self.surface.has_toplevel_focus():
            self.again()
        else:
            self.look_soon()

    def look_soon(self, *_):
        if not self.soon:
            self.soon = GLib.timeout_add(SOON_MS, self.look)

    def look(self):
        if self.soon:
            GLib.source_remove(self.soon)
            self.soon = 0
        empty = P["begin"] and not self.page and not any(
            normal(window) and not window.is_minimized() for window in self.app.desktop.windows())
        self.listen(empty)
        return False

    def listen(self, on):
        """Has the keyboard, or has not."""
        if on and self.surface is None:
            self.surface = window = Gtk.Window()
            window.set_app_paintable(True)
            window.set_visual(window.get_screen().get_rgba_visual())
            Layer.init_for_window(window)
            Layer.set_namespace(window, "tomt-skrivbord")
            # Over the windows, since neither Wayfire nor Labwc gives a surface under them the keyboard. There
            # are no windows when it is here, and Sök and the lock lie higher.
            Layer.set_layer(window, Layer.Layer.TOP)
            Layer.set_anchor(window, Layer.Edge.BOTTOM, True)
            Layer.set_exclusive_zone(window, -1)
            window.set_size_request(1, 1)
            window.connect("key-press-event", self.key)
            window.get_accessible().set_name("KLART")
        if self.surface is None:
            return
        if on:
            Layer.set_keyboard_mode(self.surface, Layer.KeyboardMode.EXCLUSIVE)
            self.surface.show()
        else:
            self.surface.hide()

    def again(self):
        """Something that had the keyboard is gone, and no window is there to take it."""
        if self.surface and self.surface.get_visible() and self.page is None:
            self.surface.hide()
            self.look_soon()

    def key(self, _window, event):
        letter = begins(event) if self.page is None else Gdk.keyval_to_unicode(event.keyval) and chr(
            Gdk.keyval_to_unicode(event.keyval)).replace("\r", "\n")
        if not letter:
            return False
        self.typed += letter
        if self.page is None:
            self.page = True
            GLib.idle_add(self.begin)
        return True

    def begin(self):
        """The page comes, with every letter that was typed while it did."""
        import stillpage
        first, self.typed = self.typed, ""
        self.page = stillpage.Begun(self.app, first, self.over)

        def there(*_):
            if self.typed:
                self.page.add(self.typed)
                self.typed = ""
            self.listen(False)
            return False
        self.page.still.view.connect("focus-in-event", there)
        # The keyboard is let go of when the page is on the screen, so no letter falls between the two.
        self.page.still.connect("map-event", lambda *_: GLib.timeout_add(50, lambda: self.listen(False)) and False)
        GLib.timeout_add(1500, lambda: bool(self.page) and there())
        return False

    def over(self):
        self.page = None
        self.look_soon()
