"""Snabbvisning: Space in Utforskaren shows the selected file without opening a program. A picture,
the first page of a PDF, the start of a text or a film without sound. ← and → step through the
folder, Enter opens the file in its program, Space or Esc closes. What a file is: preview.py."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, add, box, glass, label, quiet_titlebar, run_async
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango
from pathlib import Path
import subprocess
import tempfile

import preview


def size_text(path):
    try:
        size = path.stat().st_size
    except OSError:
        return ""
    for unit, scale in (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("kB", 1024)):
        if size >= scale:
            return f"{size / scale:.1f} {unit}".replace(".", ",")
    return f"{size} B"


class QuickLook(Gtk.Window):
    def __init__(self, page, path):
        super().__init__(title=T("Snabbvisning"), transient_for=page.win, modal=True,
                         type_hint=Gdk.WindowTypeHint.DIALOG, destroy_with_parent=True)
        glass(self)
        quiet_titlebar(self)  # The file's name is the heading; Snabbvisning stays the window's title.
        self.page, self.path, self.player, self.work = page, None, None, None
        # The most it takes; each file gets what it needs of that (preview.window_size).
        self.full = (max(480, min(960, page.win.get_allocated_width() - 60)),
                     max(360, min(720, page.win.get_allocated_height() - 40)))
        self.size = None
        self.box_size = (self.full[0] - preview.CHROME[0], self.full[1] - preview.CHROME[1])
        column = box(True, space=10, cls="quicklook")
        column.set_border_width(16)
        self.add(column)
        self.heading = add(column, label("", "section", raw=True))
        self.heading.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.area = add(column, box(True), True)
        hint = add(column, label("← → bläddrar · Enter öppnar · Mellanslag stänger", "small"))
        hint.set_halign(Gtk.Align.START)
        self.connect("key-press-event", self.key)
        self.connect("destroy", lambda *_: self.stop())
        self.show_path(path)

    # ------------------------------------------------------------------ keys
    def key(self, _, event):
        k = event.keyval
        if k in (Gdk.KEY_space, Gdk.KEY_Escape):
            self.destroy()
        elif k in (Gdk.KEY_Right, Gdk.KEY_Down, Gdk.KEY_Left, Gdk.KEY_Up):
            target = self.page.look_step(self.path, 1 if k in (Gdk.KEY_Right, Gdk.KEY_Down) else -1)
            if target and target != self.path:
                self.show_path(target)
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            path = self.path
            self.destroy()
            self.page.open_path(path.name)
        else:
            return False
        return True

    # ------------------------------------------------------------------ content
    def stop(self):
        if self.player is not None:
            from gi.repository import Gst
            self.player.set_state(Gst.State.NULL)
            self.player = None

    def show_path(self, path):
        self.stop()
        self.path = Path(path)
        self.work = object()  # A PDF still rendering for the previous file is dropped.
        for child in self.area.get_children():
            child.destroy()
        what = preview.kind(self.path)
        details = [size_text(self.path)] if what != "mapp" else [T("Mapp")]
        self.heading.set_text("  ·  ".join([self.path.name, *[d for d in details if d]]))
        try:
            self.fit_window(what)
            {"bild": self.picture, "pdf": self.pdf, "text": self.text, "film": self.film}.get(what, self.nothing)()
        except (GLib.Error, OSError, ValueError) as err:
            self.nothing(str(err))
        self.area.show_all()

    def fit_window(self, what):
        """The window as big as the file it opened with needs. Stepping with ← → keeps that size and
        fits the next file inside: a window that grew would grow off the screen from where it was
        placed, since a program cannot move its own window under Wayland."""
        natural, self.excerpt = None, None
        if what == "text":
            self.excerpt = preview.excerpt(self.path)
            natural = None if self.excerpt[1] else preview.text_extent(self.excerpt[0])
        elif what == "bild":
            _format, width, height = GdkPixbuf.Pixbuf.get_file_info(str(self.path))
            natural = (width or 0, height or 0)
        if self.size is None:
            self.size = preview.window_size(what, self.full, natural)
            self.set_default_size(*self.size)
        self.box_size = (self.size[0] - preview.CHROME[0], self.size[1] - preview.CHROME[1])

    def picture(self, source=None):
        source = str(source or self.path)
        _format, width, height = GdkPixbuf.Pixbuf.get_file_info(source)
        w, h = preview.fit(width or 0, height or 0, *self.box_size)
        image = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(source, w, h, True))
        add(self.area, image, True)

    def pdf(self):
        waiting = add(self.area, label("Läser PDF …", "small"), True)
        token, path = self.work, self.path
        folder = tempfile.mkdtemp(prefix="klart-snabbvisning-")
        prefix = Path(folder) / "sida"

        def render():
            subprocess.run(preview.pdf_command(path, prefix, self.box_size[0]), check=True,
                           capture_output=True, timeout=30)
            return prefix.with_suffix(".png")

        def done(png):
            if token is self.work and self.get_realized():
                waiting.destroy()
                self.picture(png)
                self.area.show_all()
            png.unlink(missing_ok=True)
            Path(folder).rmdir()

        def failed(err):
            if token is self.work and self.get_realized():
                waiting.set_text(T("PDF:en kunde inte visas."))
        run_async(render, done, failed)

    def text(self):
        content, cut = self.excerpt or preview.excerpt(self.path)
        view = Gtk.TextView(editable=False, cursor_visible=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        view.get_buffer().set_text(content + ("\n…" if cut else ""))
        view.set_left_margin(8)
        view.set_right_margin(8)
        scroller = Gtk.ScrolledWindow()
        scroller.add(view)
        add(self.area, scroller, True)

    def film(self):
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
        Gst.init(None)
        sink = Gst.ElementFactory.make("gtksink")
        player = Gst.ElementFactory.make("playbin")
        if sink is None or player is None:
            return self.nothing(T("Filmer kan inte visas här."))
        player.set_property("uri", Gio.File.new_for_path(str(self.path)).get_uri())
        player.set_property("video-sink", sink)
        player.set_property("mute", True)  # A film without sound, as a glance.
        add(self.area, sink.get_property("widget"), True)
        player.set_state(Gst.State.PLAYING)
        self.player = player

    def nothing(self, why=None):
        holder = add(self.area, box(True, space=8), True)
        holder.set_valign(Gtk.Align.CENTER)
        holder.set_halign(Gtk.Align.CENTER)
        text = why or (T("Mappen öppnas med Enter.") if self.path.is_dir() else
                       T("Ingen förhandsvisning för den här sortens fil. Enter öppnar den."))
        add(holder, label(text, "small", raw=True))
