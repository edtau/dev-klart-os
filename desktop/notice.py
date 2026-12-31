"""A word from KLART over whatever is on the screen: a heading and a line, low in the middle.

It never takes the keyboard, so a sentence being written goes on. A click puts it away.
"""
import design
from widgets import T, add, box, glass, label, mark
import gi
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import GLib, Gtk, GtkLayerShell as Layer  # noqa: E402

WIDTH = 52  # Characters in a line.


class Notice:
    def __init__(self):
        self.window, self.timer = None, 0

    def show(self, heading, text, seconds=0):
        self.hide()
        if not Layer.is_supported():
            return
        window = self.window = Gtk.Window()
        window.set_title(T("Besked"))
        mark(window, "notice")
        glass(window)
        Layer.init_for_window(window)
        Layer.set_namespace(window, "klart-besked")  # Wayfire blurs behind klart's (GLASS_VIEWS).
        Layer.set_layer(window, Layer.Layer.OVERLAY)
        Layer.set_anchor(window, Layer.Edge.BOTTOM, True)
        Layer.set_margin(window, Layer.Edge.BOTTOM, 2 * design.CONTENT)
        Layer.set_keyboard_mode(window, Layer.KeyboardMode.NONE)
        frame = mark(box(True, design.VSPACE // 2), "frame")
        window.get_accessible().set_name(heading + ". " + text)
        add(frame, label(heading, "notice-heading", raw=True))
        words = add(frame, label(text, "notice-text", raw=True))
        words.set_line_wrap(True)
        words.set_width_chars(min(WIDTH, len(text)))  # A short line stays on one line, a long one takes two.
        words.set_max_width_chars(WIDTH)
        clicked = Gtk.EventBox()
        clicked.add(frame)
        clicked.connect("button-release-event", lambda *_: self.hide() or True)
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
