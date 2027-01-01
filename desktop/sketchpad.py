"""A piece of the page to draw on, where the cursor stands (strokes.py). The mouse or a pen draws, Ctrl + Z
takes the last stroke away, and Esc, Enter or a click in the text is done with it.
"""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import P, T, mark
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk
import palette
import strokes


def picture(path):
    """The drawing as a pixbuf in the text's colour, or None when the picture was not drawn here."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    if not strokes.ours(text):
        return None
    loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
    try:
        loader.write(strokes.coloured(text, palette.colors(P["dark"])["ink"]).encode())
        loader.close()
    except GLib.Error:
        return None
    return loader.get_pixbuf()


class Pad(Gtk.EventBox):
    def __init__(self, drawn, done):
        """drawn: the strokes there are. done(strokes, changed) when it is finished, once."""
        super().__init__(can_focus=True)
        self.strokes, self.now, self.done, self.changed = [list(one) for one in drawn], None, done, False
        mark(self, "sketch")
        self.get_accessible().set_name(T("Rityta"))
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(strokes.WIDTH, strokes.HEIGHT)
        self.add(self.area)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_MOTION_MASK)
        self.area.connect("draw", self.draw)
        self.connect("button-press-event", self.down)
        self.connect("motion-notify-event", self.move)
        self.connect("button-release-event", self.up)
        self.connect("key-press-event", self.key)
        self.connect("focus-out-event", lambda *_: self.finish() and False)
        self.connect("realize", lambda *_: self.get_window().set_cursor(
            Gdk.Cursor.new_from_name(self.get_display(), "crosshair")))
        self.show_all()

    def draw(self, area, cr):
        colour = Gdk.RGBA()
        colour.parse(palette.colors(P["dark"])["ink"])
        Gdk.cairo_set_source_rgba(cr, colour)
        cr.set_line_width(strokes.PEN)
        cr.set_line_cap(1)
        cr.set_line_join(1)
        for stroke in [*self.strokes, *([self.now] if self.now else [])]:
            cr.move_to(*stroke[0])
            for point in stroke[1:] or [(stroke[0][0] + .1, stroke[0][1])]:
                cr.line_to(*point)
            cr.stroke()
        return False

    def down(self, _box, event):
        if event.button == 1:
            self.grab_focus()
            self.now = [(event.x, event.y)]
        return True

    def move(self, _box, event):
        if self.now:
            x, y = min(max(event.x, 0), strokes.WIDTH), min(max(event.y, 0), strokes.HEIGHT)
            self.now.append((x, y))
            self.area.queue_draw()
        return True

    def up(self, _box, event):
        if self.now and event.button == 1:
            self.strokes.append(strokes.points(strokes.path(strokes.fewer(self.now))))  # As it will be kept.
            self.now, self.changed = None, True
            self.area.queue_draw()
        return True

    def key(self, _box, event):
        ctrl = event.state & Gdk.ModifierType.CONTROL_MASK
        if ctrl and event.keyval == Gdk.KEY_z and self.strokes:
            self.strokes.pop()
            self.changed = True
            self.area.queue_draw()
        elif event.keyval in (Gdk.KEY_Escape, Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.finish()
        return True

    def finish(self):
        if self.done:
            done, self.done = self.done, None
            GLib.idle_add(lambda: done(self.strokes, self.changed) and False)
