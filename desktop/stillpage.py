"""Stilla (F11 in Anteckningar) and Klart (writing on the empty desktop): the page straight on the landscape.

The page is the same one, with everything it can do: it is saved while you write, sums count themselves and
Ctrl + Z works, because the text is Anteckningar's own (notesapp.Window), shown in one more place. There is no
frame and no heading. The sentence being written is lit and the line stays at the same height; when you stop,
or move in the text to read, all of it is lit again.
"""
import math
# widgets first: it selects GTK 3 before gi loads it.
from widgets import HOME, P, T, mark, scroll, wallpaper
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk
import cairo
import backdrop
import design
import palette
import still

READ_MS = 4000  # Without a letter for so long, you are reading.
WIDTH = 46  # Letters in a line, about.
SIZE = 1.5  # Times the reading size.
HEIGHT = .52  # Where on the screen the line being written stays.
BANDS = 12  # The veil is counted for so many strips of the picture.
OUTSIDE = .35  # How much of the veil there is at the sides of the screen.


class Still(Gtk.Window):
    def __init__(self, notes_window, left):
        """notes_window: whose page it is. left(): called when it is over, once."""
        super().__init__(title=T("Stilla"))
        self.set_application(notes_window.get_application())
        self.notes, self.left, self.timer, self.dimmed = notes_window, left, 0, False
        self.set_decorated(False)
        self.set_app_paintable(True)
        mark(self, "still")
        self.ground = self.size = None
        self.view = Gtk.TextView(buffer=notes_window.text, wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=True,
                                 pixels_below_lines=8, pixels_inside_wrap=6)
        self.view.get_accessible().set_name(T("Anteckning"))
        mark(self.view, "still-text")
        self.scroller = scroll(self.view, Gtk.PolicyType.NEVER)
        self.scroller.get_vscrollbar().hide()
        self.scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.EXTERNAL)
        self.add(self.scroller)
        self.style = Gtk.CssProvider()
        for widget in (self, self.view):
            widget.get_style_context().add_provider(self.style, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        self.connect("draw", self.draw)
        self.connect("size-allocate", self.sized)
        self.view.connect("key-press-event", self.key)
        notes_window.styled = lambda: self.light(self.dimmed)  # A line that is formatted anew loses its tags.
        self.signals = [self.view.get_buffer().connect("changed", self.written)]
        self.connect("destroy", self.over)
        self.fullscreen()
        self.show_all()
        self.view.grab_focus()

    # ------------------------------------------------------------ the landscape
    def sized(self, _window, area):
        size = area.width, area.height, self.get_scale_factor(), str(wallpaper()), P["dark"], P["flat"]
        if size == self.size or area.width < 200:
            return
        self.size = size
        # A column of text in the middle, and the line being written a little below it.
        column = min(round(WIDTH * design.TYPE["reading"] * SIZE * .56), area.width - 2 * design.CONTENT)
        side = (area.width - column) // 2
        self.column = side, column
        self.view.set_left_margin(side)
        self.view.set_right_margin(side)
        self.view.set_top_margin(round(area.height * HEIGHT) - 60)
        self.view.set_bottom_margin(round(area.height * (1 - HEIGHT)))
        self.paint(*size[:3])
        GLib.idle_add(self.follow)

    def picture(self, width, height):
        """The wallpaper as the desktop has it, or nothing for the plain colour: (pixbuf, x, y)."""
        if P["flat"]:
            return None
        path = str(wallpaper())
        try:
            _format, w, h = GdkPixbuf.Pixbuf.get_file_info(path)
            wide, tall, x, y = backdrop.cover(w, h, width, height)
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(path, wide, tall, False), x, y
        except (GLib.Error, TypeError):
            return None

    def rows(self, found):
        """What is behind the column of text, small: BANDS rows of pixels."""
        if found is None:
            return [[palette._rgb(palette.FLAT)]] * BANDS
        pixbuf, x, y = found
        width, height, scale = self.size[:3]
        side, column = self.column
        left = max(0, (side - design.CONTENT) * scale - x)
        across = min(pixbuf.get_width() - left, (column + 2 * design.CONTENT) * scale)
        part = GdkPixbuf.Pixbuf.new_subpixbuf(pixbuf, left, -y, across, height * scale)
        small = part.scale_simple(96, BANDS * 6, GdkPixbuf.InterpType.BILINEAR)
        data, row, n = small.get_pixels(), small.get_rowstride(), small.get_n_channels()
        return [[tuple(data[line * row + place * n:line * row + place * n + 3]) for line in range(band * 6, band * 6 + 6)
                 for place in range(96)] for band in range(BANDS)]

    def paint(self, width, height, scale):
        """The landscape with as much of a veil as the text takes, once: a letter only draws a piece of it."""
        found = self.picture(width * scale, height * scale)
        self.veils, ink, dim = still.readable(self.rows(found), P["dark"])
        self.ground = cairo.ImageSurface(cairo.FORMAT_RGB24, width * scale, height * scale)
        cr = cairo.Context(self.ground)
        if found:
            Gdk.cairo_set_source_pixbuf(cr, *found)
        else:
            cr.set_source_rgb(*(value / 255 for value in palette._rgb(palette.FLAT)))
        cr.paint()
        cr.scale(scale, scale)
        tone = [value / 255 for value in still.VEIL[P["dark"]]]
        down = cairo.LinearGradient(0, 0, 0, height)
        for band, share in enumerate(self.veils):
            down.add_color_stop_rgba((band + .5) / BANDS, *tone, share)
        # Less of it where there is no text, and no edge to be seen where it begins.
        across, (side, _column) = cairo.LinearGradient(0, 0, width, 0), self.column
        full = max(.001, (side - design.CONTENT) / width)
        for step in range(11):
            share = OUTSIDE + (1 - OUTSIDE) * (1 - math.cos(math.pi * step / 10)) / 2
            across.add_color_stop_rgba(full * step / 10, 0, 0, 0, share)
            across.add_color_stop_rgba(1 - full * step / 10, 0, 0, 0, share)
        cr.set_source(down)
        cr.mask(across)
        self.ground.set_device_scale(scale, scale)
        self.ink, self.dim = "#%02x%02x%02x" % ink, "#%02x%02x%02x" % dim
        self.style.load_from_data((
            f"textview.still-text, textview.still-text text {{ background: transparent; color: {self.ink}; caret-color: {self.ink}; "
            f"font-family: {palette.SANS}; font-size: {round(design.TYPE['reading'] * SIZE)}px; }} "
            f"textview.still-text text selection {{ background: alpha({self.ink}, .2); }}").encode())
        self.light(self.dimmed)

    def draw(self, _window, cr):
        if self.ground:
            cr.set_source_surface(self.ground, 0, 0)
            cr.paint()
        return False

    # ------------------------------------------------------------ the sentence
    def written(self, *_):
        if self.notes.loading:
            return
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(READ_MS, self.reading)
        GLib.idle_add(self.lit)

    def lit(self):
        if self.view.get_buffer() is not None and self.timer:
            self.light(True)
            self.follow()
        return False

    def reading(self):
        self.timer = 0
        self.light(False)
        return False

    def light(self, dimmed):
        """Dimmed but for the sentence at the cursor, or all of it as light."""
        text, table = self.notes.text, self.notes.text.get_tag_table()
        tag = table.lookup("dimmed") or text.create_tag("dimmed")
        tag.set_priority(table.get_size() - 1)  # Over a heading's and a tick's own colours.
        start, end = text.get_bounds()
        text.remove_tag(tag, start, end)
        self.dimmed = dimmed
        if not dimmed:
            return
        tag.set_property("foreground", self.dim)
        at = text.get_iter_at_mark(text.get_insert()).get_offset()
        first, last = still.sentence(text.get_slice(start, end, True), at)
        text.apply_tag(tag, start, text.get_iter_at_offset(first))
        text.apply_tag(tag, text.get_iter_at_offset(last), end)

    def follow(self):
        if self.view.get_buffer() != self.notes.text:
            return False  # It has closed since.
        self.view.scroll_to_mark(self.notes.text.get_insert(), 0, True, 0, HEIGHT)
        return False

    def key(self, view, event):
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        if event.keyval in (Gdk.KEY_Escape, Gdk.KEY_F11):
            self.destroy()
            return True
        if event.keyval in (Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Page_Up, Gdk.KEY_Page_Down, Gdk.KEY_Home, Gdk.KEY_End) and not (
                state & Gdk.ModifierType.MOD1_MASK):
            if self.timer:
                GLib.source_remove(self.timer)
                self.timer = 0
            self.light(False)
            GLib.idle_add(self.follow)
            return False
        if state == Gdk.ModifierType.MOD1_MASK and event.keyval == Gdk.KEY_Up:
            return True  # The layers are seen in Anteckningar.
        if state == Gdk.ModifierType.CONTROL_MASK and Gdk.keyval_to_lower(event.keyval) == Gdk.KEY_s:
            self.notes.flush()
            return True
        if state == Gdk.ModifierType.CONTROL_MASK and Gdk.keyval_to_lower(event.keyval) == Gdk.KEY_d:
            return True  # Drawing takes a mouse and a page of its own.
        return self.notes.key(view, event)

    def over(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        for signal in self.signals:
            self.notes.text.disconnect(signal)
        self.signals, self.notes.styled = [], None
        self.light(False)
        self.ground = None
        if self.left:
            left, self.left = self.left, None
            left()


class Begun:
    """A page that began on the empty desktop: it gets its name and its section from what it says."""

    def __init__(self, app, text, done):
        import notes
        import notesapp
        self.app, self.done, base = app, done, notes.root(HOME)
        base.mkdir(exist_ok=True)
        notes.first_run(base)
        self.window = notesapp.Window(app, base.resolve(), shown=False)
        section = still.place(base.resolve(), text)
        section.mkdir(parents=True, exist_ok=True)
        self.window.open(notes.new_page(section, T("Ny sida")))
        self.still = Still(self.window, self.left)
        self.add(text)

    def add(self, text):
        """What was typed before the page was there."""
        self.window.text.insert_at_cursor(text)

    def left(self):
        import notes
        window, page = self.window, self.window.page
        text = window.contents()
        window.flush()
        if len(text.split()) < 2 and len(text.strip()) < 3:  # An elbow on the keyboard is no page.
            window.page = window.rings = None
            page.unlink(missing_ok=True)
        else:
            try:
                section = still.place(window.base, text)
                section.mkdir(parents=True, exist_ok=True)
                import rings
                window.kept()
                new = notes.free(section, still.title(text), ".md")
                page.rename(new)
                rings.moved(page, new)
                pictures = page.parent / notes.PICTURES
                if section != page.parent and pictures.is_dir():
                    for _line, picture in notes.pictures(page, text):
                        (section / notes.PICTURES).mkdir(exist_ok=True)
                        picture.rename(section / notes.PICTURES / picture.name)
                window.page = window.rings.page = new
                window.section, window.notebook = new.parent, new.parent.parent
                window.remember()
                import search
                search.remember(new, P["search_memory"])
            except OSError as err:  # It is saved where it was begun.
                from widgets import message
                message(None, str(err))
        window.destroy()
        self.done()
