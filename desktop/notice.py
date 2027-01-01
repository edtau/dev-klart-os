"""A word from KLART over whatever is on the screen, low in the middle: Notice is a heading and a
line, Level what the volume or light keys just changed.

They never take the keyboard, so a sentence being written goes on. A click puts a Notice away.
"""
import design
from widgets import T, add, box, glass, label, mark
import gi
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import GLib, Gtk, GtkLayerShell as Layer  # noqa: E402

WIDTH = 52  # Characters in a line.
NAME = 14  # Room for the longest name, so that the bar does not move.


MOMENT = 1300  # Milliseconds a level stays after the last press.


def over(namespace, bottom):
    """A window above all others, so far from the screen's lower edge, that no key ever reaches."""
    window = mark(Gtk.Window(), "notice")
    glass(window)
    Layer.init_for_window(window)
    Layer.set_namespace(window, namespace)  # Wayfire blurs behind klart's (GLASS_VIEWS).
    Layer.set_layer(window, Layer.Layer.OVERLAY)
    Layer.set_anchor(window, Layer.Edge.BOTTOM, True)
    Layer.set_margin(window, Layer.Edge.BOTTOM, bottom)
    Layer.set_keyboard_mode(window, Layer.KeyboardMode.NONE)
    return window


class Level:
    """Its name, a bar and the per cent. One window, changed in place while the key is held down."""

    def __init__(self):
        self.window, self.timer = None, 0

    def make(self):
        # Higher up than a Notice, so that both can be read.
        self.window = over("klart-niva", 6 * design.CONTENT)
        row = mark(box(space=design.SPACE), "frame")
        self.name = add(row, label("", raw=True))
        self.name.set_width_chars(NAME)
        self.bar = add(row, Gtk.ProgressBar(valign=Gtk.Align.CENTER))
        self.bar.set_size_request(design.SIDEBAR, -1)
        self.words = add(row, label("", "notice-text", raw=True))
        self.words.set_width_chars(5)
        self.words.set_xalign(1)
        self.window.add(row)
        row.show_all()

    def show(self, name, percent, words):
        if self.window is None:
            if not Layer.is_supported():
                return
            self.make()
        self.name.set_text(name)
        self.bar.set_fraction(percent / 100)
        self.words.set_text(words)
        self.window.set_title(f"{name} {words}".strip())
        self.window.show()
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(MOMENT, self.passed)

    def passed(self):
        self.timer = 0
        self.window.destroy()  # The keys are seldom used: nothing is kept for them.
        self.window = None
        return False


class Notice:
    def __init__(self):
        self.window, self.timer = None, 0

    def show(self, heading, text, seconds=0, then=lambda: None):
        self.hide()
        if not Layer.is_supported():
            return
        window = self.window = over("klart-besked", 2 * design.CONTENT)
        window.set_title(T("Besked"))
        frame = mark(box(True, design.VSPACE // 2), "frame")
        window.get_accessible().set_name(heading + ". " + text)
        add(frame, label(heading, "notice-heading", raw=True))
        words = add(frame, label(text, "notice-text", raw=True))
        words.set_line_wrap(True)
        words.set_width_chars(min(WIDTH, len(text)))  # A short line stays on one line, a long one takes two.
        words.set_max_width_chars(WIDTH)
        clicked = Gtk.EventBox()
        clicked.add(frame)
        clicked.connect("button-release-event", lambda *_: (self.hide(), then()) and True)
        window.add(clicked)
        window.show_all()
        if seconds:
            self.timer = GLib.timeout_add_seconds(seconds, self.passed)

    def passed(self):
        self.timer = 0
        self.hide()
        return False

    def hide(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if self.window:
            self.window.destroy()
            self.window = None
