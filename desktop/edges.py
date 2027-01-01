"""Undan on the screen: the two glass edges the neighbours are seen through, and when to move (aside.py).

An edge lies over a window that is mostly outside the screen and blurs it, as Wayfire does behind all of
KLART's glass. At its foot is what the window shows. A click brings it in, as Super + ← and → do.
"""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import P, glass_active, mark
import gi
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import GLib, Gtk, GtkLayerShell as Layer, Pango  # noqa: E402
import aside  # noqa: E402
import design  # noqa: E402
from windows import titled  # noqa: E402

SOON_MS = 30  # Several windows may open or close at once.


class Edge:
    """One of the two. side: -1 for the left, 1 for the right."""

    def __init__(self, side, go):
        self.side, self.size = side, None
        self.window = window = Gtk.Window()
        window.set_visual(window.get_screen().get_rgba_visual())
        mark(window, "edge")  # Not widgets.glass: that is made for text to lie on, and lets almost nothing through.
        window.set_app_paintable(True)
        Layer.init_for_window(window)
        Layer.set_namespace(window, "klart-kant")  # Wayfire blurs behind klart's (GLASS_VIEWS).
        Layer.set_layer(window, Layer.Layer.TOP)
        Layer.set_anchor(window, Layer.Edge.LEFT if side < 0 else Layer.Edge.RIGHT, True)
        Layer.set_anchor(window, Layer.Edge.TOP, True)
        Layer.set_keyboard_mode(window, Layer.KeyboardMode.NONE)
        Layer.set_exclusive_zone(window, -1)
        pane = Gtk.EventBox()
        self.name = mark(Gtk.Label(valign=Gtk.Align.END, halign=Gtk.Align.CENTER, margin=design.VSPACE), "edge-name")
        self.name.set_ellipsize(Pango.EllipsizeMode.END)
        pane.add(mark(self.name, "small"))
        pane.connect("button-press-event", lambda *_: go(side) or True)
        window.add(pane)
        pane.show_all()

    def show(self, title, screen):
        if title is None:
            self.window.hide()
            return
        name = titled(title)[0].rpartition("  ·  ")
        name = name[0] or name[2]  # "Personer  ·  Anteckningar" is the page Personer.
        self.name.set_text(f"← {name}" if self.side < 0 else f"{name} →")
        self.window.set_title(name)
        _x, top, _width, height = aside.middle(screen)
        size = aside.edge(screen), height, top - screen[1]
        if size != self.size:
            self.size = size
            self.window.set_size_request(size[0], size[1])
            self.window.resize(size[0], size[1])
            Layer.set_margin(self.window, Layer.Edge.TOP, size[2])
        mark(self.window, "clear", glass_active())  # Without blur the edge has to be denser.
        self.window.set_visible(size[0] > 0)


class Undan:
    def __init__(self, desktop, wayfire):
        self.desktop, self.soon, self.on = desktop, 0, True
        self.edges = Edge(-1, lambda side: self.step(side)), Edge(1, lambda side: self.step(side))
        self.aside = aside.Aside(wayfire, self.draw, lambda ms, call: GLib.timeout_add(ms, lambda: call() and False),
                                 lambda: P["motion"])
        self.signals = [desktop.screen.connect(signal, self.look_soon)
                        for signal in ("window-opened", "window-closed", "active-window-changed")]
        self.look_soon()

    def draw(self, left, right, screen):
        for edge, title in zip(self.edges, (left, right)):
            edge.show(title, screen)

    def look_soon(self, *_):
        if not self.soon and self.on:
            self.soon = GLib.timeout_add(SOON_MS, self.look)

    def look(self):
        self.soon = 0
        if self.on:
            self.ask(self.aside.look)
        return False

    def step(self, by):
        self.ask(lambda: self.aside.go(by))

    def key(self, number):
        """From Wayfire's keys: 0 and 1 to the left and right, 2 and 3 to compare."""
        by = 1 if number % 2 else -1
        self.ask(lambda: self.aside.compare(by) if number > 1 else self.aside.go(by))

    @staticmethod
    def ask(act):
        try:
            act()
        except OSError:
            pass  # Wayfire did not answer: the windows stay where they are.

    def stop(self):
        self.on = False
        for signal in self.signals:
            self.desktop.screen.disconnect(signal)
        self.ask(self.aside.back)
        for edge in self.edges:
            edge.window.destroy()
