"""Be in Sök: what a sentence will come to, in words and as it will look, before anything has been done.

Enter does it, Esc leaves it. The sheets to the right are the first pages of the book itself (bookpdf.sheets), or
the files it is about. What was asked for last can be taken back: "ångra" in Sök, or Ctrl + Z in Utforskaren.
"""
import sys
from pathlib import Path

# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, add, box, label, mark, run_async
from gi.repository import GLib, Gtk
import ask
import design

SHEETS, LARGE, SMALL = 3, 164, 116  # Across, in points: the first is seen best.
TALL = 595 / 420
SOON_MS = 90  # After the last letter.


def sheet_of(path, name, wide):
    """A file as a sheet of paper: the picture, the first page of the text, or only its name."""
    import bookpdf
    import cairo
    suffix = path.suffix.lower()
    if suffix in (*ask.PICTURES, *ask.TEXTS) and path.is_file():
        try:
            return bookpdf.sheets(bookpdf.parts([path]), 1, wide / bookpdf.WIDTH)[0]
        except (OSError, ValueError, IndexError):
            pass
    sheet = cairo.ImageSurface(cairo.FORMAT_RGB24, wide, round(wide * TALL))
    cr = cairo.Context(sheet)
    cr.set_source_rgb(1, 1, 1)
    cr.paint()
    cr.scale(wide / bookpdf.WIDTH, wide / bookpdf.WIDTH)
    setter = bookpdf.Setter(lambda: cr)
    setter.new(numbered=False)
    for n, words in enumerate([name, *inside(path)]):
        setter.text(bookpdf.Block("h1" if not n else "para", words), True)
        if setter.y > bookpdf.HEIGHT - bookpdf.FOOT - 40:
            break
    return sheet


def inside(path, most=14):
    """What is in a folder or an archive, by name."""
    import zipfile
    try:
        if path.is_dir():
            return sorted(one.name for one in path.iterdir() if one.name[0] != ".")[:most]
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                return archive.namelist()[:most]
    except (OSError, zipfile.BadZipFile):
        pass
    return []


def sheets(plan, scale):
    """[cairo surface] to show for a plan, off the GTK loop."""
    wide = [round(size * scale) for size in (LARGE, *[SMALL] * (SHEETS - 1))]
    if plan.verb == ask.BOOK and not any(path.suffix.lower() == ".pdf" for path in plan.items):
        import bookpdf
        # The first page of each, rather than three pages of the first.
        return [bookpdf.sheets(bookpdf.parts([path]), 1, size / bookpdf.WIDTH)[0] for path, size in zip(plan.items, wide)]
    names = plan.names or [path.name for path in plan.items]
    return [sheet_of(path, name, size) for path, name, size in zip(plan.items, names, wide)]


class View(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.set_no_show_all(True)
        self.asked, self.soon, self.plan = 0, 0, None
        middle = add(self, mark(box(False, design.CONTENT), "asked"))
        self.words = add(middle, box(True, design.VSPACE), True)
        self.paper = add(middle, box(False, design.VSPACE))
        self.paper.set_valign(Gtk.Align.START)
        foot = add(self, mark(box(False, design.CONTENT), "ask-keys"))
        for key, does in (("Enter", "gör det"), ("Esc", "låter bli")):
            both = add(foot, Gtk.Label())
            both.set_markup(f"<b>{key}</b> {GLib.markup_escape_text(T(does))}")
        self.how = Gtk.Label(xalign=1)
        mark(self.how, "ask-how")
        foot.pack_end(self.how, False, False, 0)
        for child in self.get_children():
            child.show_all()

    def show_plan(self, plan, by_model=False):
        if plan == self.plan and self.get_visible():
            return
        self.plan = plan
        for child in self.words.get_children():
            child.destroy()
        add(self.words, label(T("Så här blir det"), "ask-heading", raw=True))
        for n, sentence in enumerate([*plan.lines, plan.promise]):
            line = add(self.words, label(sentence, "ask-promise" if n == len(plan.lines) else "ask-line", raw=True))
            line.set_line_wrap(True)
            line.set_xalign(0)
        self.words.show_all()
        self.get_accessible().set_name(" ".join([*plan.lines, plan.promise]))
        self.how.set_text(T("Tolkat av AI:n här på datorn, utan nät") if by_model else "")
        self.show()
        self.asked += 1
        if self.soon:
            GLib.source_remove(self.soon)
        self.soon = GLib.timeout_add(SOON_MS, self.look, plan, self.asked)

    def look(self, plan, number):
        self.soon = 0
        scale = self.get_scale_factor()

        def done(found):
            if number != self.asked or not self.get_visible():
                return
            for child in self.paper.get_children():
                child.destroy()
            for sheet in found:
                sheet.set_device_scale(scale, scale)
                shown = add(self.paper, mark(Gtk.Image.new_from_surface(sheet), "ask-sheet"))
                shown.set_valign(Gtk.Align.START)
            self.paper.show_all()
        run_async(lambda: sheets(plan, scale), done,
                  lambda err: print("KLART: nothing to show for what was asked:", repr(err), file=sys.stderr, flush=True))
        return False

    def clear(self):
        self.asked += 1
        self.plan = None
        for child in self.paper.get_children():
            child.destroy()
        self.hide()


def finder(app, files, memory):
    """Where the words lead, from what the desktop knows right now."""
    from folder import Folder
    here, chosen = None, ()
    page = app.last.current() if app.last else None
    if isinstance(page, Folder):
        here, chosen = page.history.path, page.selection()
    kinds = {}
    for key in ("DESKTOP", "DOWNLOAD", "DOCUMENTS", "PICTURES", "MUSIC", "VIDEOS"):
        found = GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + key))
        if found and Path(found).is_dir():
            kinds[key] = Path(found)
    from widgets import HOME
    return lambda: ask.Finder(HOME, files, here, chosen, memory.weight if memory else lambda path: 0, kinds)


def carry_out(app, plan, opened):
    """Does it, off the loop. opened(path): shows a book that has been made."""
    import deeds
    import notice
    from widgets import message
    if app.transferring:
        message(None, T("En överföring pågår redan"))
        return
    app.transferring, app.undo = True, None
    word = app.word = getattr(app, "word", None) or notice.Notice()
    word.show(T("Arbetar …"), plan.lines[0])

    def finish(result=None, error=None):
        app.transferring = False
        word.hide()
        if error is not None:
            message(None, str(error))
            return
        out, app.undo = result
        again(app)
        if plan.verb == ask.BOOK:
            opened(str(out))
        word.show(out.name if plan.verb not in (ask.TRASH, ask.MOVE, ask.COPY) else T("Klart"), T("Skriv ångra i Sök för att ta tillbaka det."), 6)
    run_async(lambda: deeds.do(plan), finish, lambda error: finish(error=error))


def take_back(app):
    """What was done last, here or in Utforskaren."""
    import notice
    from widgets import message
    if not app.undo or app.transferring:
        return
    back, app.undo, app.transferring = app.undo, None, True
    word = app.word = getattr(app, "word", None) or notice.Notice()

    def finish(error=None):
        app.transferring = False
        again(app)
        if error is not None:
            message(None, str(error))
        else:
            word.show(T("Ångrat"), T("Allt är som det var."), 4)
    run_async(back if callable(back) else lambda: returned(back), lambda _: finish(), finish)


def returned(undo):
    """What Utforskaren remembers: (whether it was moved, [(where it is, where it was)])."""
    import deeds
    from model import transfer
    move, made = undo
    for new, home in made:
        if move:
            transfer((new,), home, True)
        else:
            deeds.trash(new)


def again(app):
    """Folders that are open show what is there now."""
    from folder import Folder
    for window in app.get_windows():
        tabs = getattr(window, "tabs", None)
        for page in tabs.get_children() if isinstance(tabs, Gtk.Notebook) else ():
            if isinstance(page, Folder):
                page.reload()
