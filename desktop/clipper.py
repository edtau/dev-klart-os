"""Skärmklipp: the screen stands still, one pulls a rectangle and has its picture.

Super + Shift + S or Print Screen. The picture is taken first, so a menu that is open is in it. Then
it lies over the screen under a veil, and what is chosen is clear. Letting go copies the clip, to be
pasted anywhere, and saves it in Skärmklipp in Bilder. Enter takes the whole screen, and Esc or the
right button none of it. clip.py has the rules; this draws.

KLART LUFT: no toolbar and no questions. The clip is there when the button is let go.
"""
from datetime import datetime

import gi
# widgets first: it selects GTK 3 before gi loads it.
from widgets import HOME, T, run_async
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell as Layer  # noqa: E402
import cairo  # noqa: E402
import clip  # noqa: E402
import notice  # noqa: E402
import palette  # noqa: E402
from switcher import run_grim  # noqa: E402

GONE_MS = 90  # What KLART itself had on the screen has left it by then.
SAID_S = 5


class Screen:
    """One monitor: its picture, the veil and what is chosen of it."""

    def __init__(self, owner, monitor, area, picture, keyboard):
        self.owner, self.picture = owner, picture
        self.size = area.width, area.height
        self.start = self.end = None
        # Drawn over and over while the rectangle is pulled: made ready once.
        self.surface = Gdk.cairo_surface_create_from_pixbuf(picture, 1, None)
        self.window = Gtk.Window(title=T("Skärmklipp"))
        Layer.init_for_window(self.window)
        Layer.set_namespace(self.window, "skarmklipp")  # Not klart's: Wayfire would blur behind it for nothing.
        Layer.set_layer(self.window, Layer.Layer.OVERLAY)
        Layer.set_monitor(self.window, monitor)
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(self.window, edge, True)
        Layer.set_exclusive_zone(self.window, -1)
        Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.EXCLUSIVE if keyboard else Layer.KeyboardMode.NONE)
        self.paper = Gtk.DrawingArea()
        self.paper.get_accessible().set_name(T("Dra en ruta. Enter tar hela skärmen, Esc avbryter."))
        self.paper.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                              Gdk.EventMask.BUTTON1_MOTION_MASK)
        self.paper.connect("draw", self.draw)
        self.paper.connect("button-press-event", self.press)
        self.paper.connect("motion-notify-event", self.pull)
        self.paper.connect("button-release-event", self.let_go)
        self.window.connect("key-press-event", self.key)
        self.window.connect("realize", lambda w: w.get_window().set_cursor(
            Gdk.Cursor.new_from_name(w.get_display(), "crosshair")))
        self.window.add(self.paper)
        self.window.show_all()

    def chosen(self):
        return clip.chosen(self.start, self.end, self.size) if self.start else None

    def draw(self, _paper, pen):
        width, height = self.size
        pen.save()
        pen.scale(width / self.picture.get_width(), height / self.picture.get_height())
        pen.set_source_surface(self.surface, 0, 0)
        pen.paint()
        pen.restore()
        area = self.chosen()
        pen.rectangle(0, 0, width, height)
        if area:
            pen.rectangle(*area)
            pen.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        pen.set_source_rgba(*palette.CLIP_VEIL)
        pen.fill()
        if area:  # Seen also where the screen is as dark as its veil.
            x, y, across, down = area
            pen.rectangle(x - .5, y - .5, across + 1, down + 1)
            pen.set_line_width(1)
            pen.set_source_rgba(*palette.CLIP_EDGE)
            pen.stroke()
        return True

    def moved(self, end):
        """Only what changed is drawn anew: an old computer follows the hand too."""
        points = [self.start, self.end, end]
        self.end = end
        left, top = (min(p[n] for p in points) for n in (0, 1))
        right, bottom = (max(p[n] for p in points) for n in (0, 1))
        self.paper.queue_draw_area(int(left) - 3, int(top) - 3, int(right - left) + 7, int(bottom - top) + 7)

    def press(self, _paper, event):
        if event.button == Gdk.BUTTON_SECONDARY:
            self.owner.close()
        elif event.button == Gdk.BUTTON_PRIMARY and event.type == Gdk.EventType.BUTTON_PRESS:
            self.start = self.end = (event.x, event.y)
        return True

    def pull(self, _paper, event):
        if self.start:
            self.moved((event.x, event.y))
        return True

    def let_go(self, _paper, event):
        if event.button != Gdk.BUTTON_PRIMARY or not self.start:
            return True
        self.moved((event.x, event.y))
        area = self.chosen()
        self.start = self.end = None
        if area:
            self.owner.take(self, area)
        return True

    def key(self, _window, event):
        if event.keyval == Gdk.KEY_Escape:
            self.owner.close()
        elif event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.owner.take(self.owner.under_pointer(), None)
        return True


class Clipper:
    def __init__(self, app):
        if not Layer.is_supported():
            raise OSError("no layer-shell")
        self.app, self.screens, self.busy = app, [], False
        self.word = notice.Notice()

    def open(self):
        """Once more while it is open changes nothing: the rectangle being pulled stays."""
        if self.screens or self.busy:
            return
        self.busy = True
        if self.word.window:  # The last clip's word is not in the next.
            self.word.hide()
            GLib.timeout_add(GONE_MS, lambda: self.look() and False)
        else:
            self.look()

    def look(self):
        display = Gdk.Display.get_default()
        monitors = [(monitor, monitor.get_geometry()) for monitor in map(display.get_monitor, range(display.get_n_monitors()))]
        asked = [clip.grim_args((area.x, area.y, area.width, area.height)) for _monitor, area in monitors]

        def ready(pictures):
            self.busy = False
            # Not in the thread: GDK's pictures are made where they are drawn.
            self.screens = [Screen(self, monitor, area, self.picture(data), n == 0)
                            for n, ((monitor, area), data) in enumerate(zip(monitors, pictures))]
        run_async(lambda: [run_grim(args) for args in asked], ready, self.failed)

    @staticmethod
    def picture(data):
        width, height, start = clip.ppm(data)
        return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(data[start:start + width * height * 3]),
                                               GdkPixbuf.Colorspace.RGB, False, 8, width, height, width * 3)

    def failed(self, err):
        self.busy = False
        self.close()
        self.word.show(T("Skärmklippet gick inte"), str(err), 8)

    def under_pointer(self):
        """The screen where the pointer is, for Enter."""
        display = Gdk.Display.get_default()
        for screen in self.screens:
            window, _x, _y = display.get_default_seat().get_pointer().get_window_at_position()
            if window is not None and window.get_toplevel() == screen.window.get_window():
                return screen
        return self.screens[0]

    def take(self, screen, area):
        picture = screen.picture
        size = picture.get_width(), picture.get_height()
        if area:
            # A copy, so that the rest of the screen's picture is let go of.
            picture = picture.new_subpixbuf(*clip.pixels(area, screen.size, size)).copy()
        # Before the veil goes: Wayland lets only the one in use put something on the clipboard.
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_image(picture)
        self.close()
        pictures = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or str(HOME)

        def save():
            place = clip.folder(pictures)
            place.mkdir(parents=True, exist_ok=True)
            path = clip.file_for(place, datetime.now())
            # Whole before it has its name: Utforskaren shows the folder while the file is written.
            unfinished = path.with_name(f".{path.name}")
            try:
                picture.savev(str(unfinished), "png", ["compression"], ["6"])
                unfinished.rename(path)
            finally:
                unfinished.unlink(missing_ok=True)
            return path

        def saved(path):
            self.word.show(T("Skärmklippet är kopierat"), T("Klistra in med Ctrl + V. Klicka här för att visa filen."),
                           SAID_S, lambda: self.app.asked(["files", str(path.parent)]))

        def unsaved(err):  # A full disk: it can still be pasted.
            self.word.show(T("Skärmklippet är kopierat"), T("Det kunde inte sparas som fil: {err}", err=err), 8)
        run_async(save, saved, unsaved)

    def close(self):
        screens, self.screens = self.screens, []
        for screen in screens:
            screen.window.destroy()
            screen.picture = screen.surface = None
