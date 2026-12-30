"""klart-spela's message when a game cannot start: a small KLART window instead of one line in the
search panel. A short heading, the explanation wrapped, the command or folder in its own row that
copies or opens with a click, and for a missing emulator one Installera button that goes through
the store's helper (pkexec + klart-program), with the same progress as in Program.

The window follows KLART LUFT: square, the workspace palette and glass, Inter, quiet type.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading

# widgets first: it selects GTK 3, reads the preferences and the language.
from widgets import T, add, box, glass, label, mark, quiet_titlebar, use_style
from gi.repository import Gdk, GLib, Gtk, Pango
import catalog

WIDTH = 46  # Characters per line of the explanation: wide enough that nothing is cut.


def installable(package, which=shutil.which):
    """The store's helper can install this emulator here: its key, pkexec and the helper exist."""
    return (bool(package) and package in catalog.BY_KEY and which("pkexec") is not None
            and os.path.exists(catalog.HELPER))


def first_sentence(text):
    """The first sentence: what the missing program is. The rest (the command) is for when KLART
    cannot install it itself."""
    head, dot, _rest = text.partition(". ")
    return head + "." if dot else text


def wrapped(text, cls=None):
    item = label(text, cls, raw=True)
    item.set_line_wrap(True)
    item.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    item.set_max_width_chars(WIDTH)
    item.set_width_chars(WIDTH)
    return item


class GameMessage(Gtk.Window):
    def __init__(self, err, start=None):
        """err: retro.Missing. start: called after a successful install to try the game again."""
        super().__init__(title=T("Spel"))
        self.err, self.start, self.done, self.alive = err, start, False, True
        self.connect("destroy", lambda *_: setattr(self, "alive", False))
        glass(self)
        quiet_titlebar(self)  # The heading says what is missing; the title row only said Spel.
        mark(self, "game-message")
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("key-press-event", self.key)
        page = box(True, space=14, cls="paper")
        page.set_border_width(28)
        self.add(page)
        add(page, wrapped(err.title or T("Spelet kunde inte starta"), "message-title"))
        # KLART LUFT, next level: one sentence and one action. When KLART can install what is
        # missing: what the program is and how much it fetches, then Installera, with a quiet
        # Inte nu beside it. Otherwise the explanation and the command or folder say what to do.
        can_install = installable(err.package)
        self.lead = None
        if err.text and can_install:
            self.lead = add(page, wrapped(first_sentence(err.text)))
            threading.Thread(target=self.measure, daemon=True).start()
        if err.text and not can_install:
            add(page, wrapped(err.text))
        if err.code and not can_install:
            add(page, self.code_row(err))
        self.progress = add(page, Gtk.ProgressBar())
        self.progress.set_no_show_all(True)
        self.status = add(page, wrapped("", "small"))
        self.status.set_no_show_all(True)
        buttons = add(page, box(space=8))
        add(buttons, box(), True)
        # Inte nu says plainly that nothing happens without Installera; Esc closes too.
        self.close_button = add(buttons, self.make_button(T("Inte nu") if can_install else T("Stäng"), self.destroy,
                                                          "quiet-action" if can_install else None))
        self.install_button = None
        if can_install:
            self.install_button = add(buttons, self.make_button(T("Installera"), self.install, "primary"))
            self.install_button.set_can_default(True)
            self.install_button.grab_default()
        self.show_all()
        (self.install_button or self.close_button).grab_focus()
        self.code_hint = getattr(self, "code_hint", None)

    def measure(self):
        """How much the install fetches, from apt, without a password: added to the sentence when
        apt can say, left out when it cannot."""
        offer = catalog.BY_KEY.get(self.err.package)
        mb = catalog.download_mb(offer.packages) if offer and offer.packages else None
        if mb:
            GLib.idle_add(self.show_size, first_sentence(self.err.text) + " " +
                          T("Den hämtas från internet, omkring {mb} MB.", mb=mb))

    def show_size(self, text):
        if self.alive:  # apt can answer after the window was closed.
            self.lead.set_text(text)
        return False

    def make_button(self, title, action, cls=None):
        b = Gtk.Button(label=title)
        b.connect("clicked", lambda *_: action())
        return mark(b, cls) if cls else b

    def code_row(self, err):
        """The command, or the folder to put files in, as its own row. A click copies the command
        or opens the folder in Utforskaren; the hint on the right says which."""
        row = mark(Gtk.Button(), "code")
        inner = box(space=12)
        text = add(inner, label(err.code, "code-text", raw=True), True)
        text.set_selectable(False)
        text.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.code_hint = add(inner, label(T("Öppna mappen") if err.folder else T("Kopiera"), "small", raw=True))
        row.add(inner)
        row.get_accessible().set_name(err.code)
        row.connect("clicked", lambda *_: self.use_code())
        return row

    def use_code(self):
        if self.err.folder:
            folder = Path(self.err.folder)
            folder.mkdir(parents=True, exist_ok=True)
            try:
                subprocess.Popen(["klart", "files", str(folder)], start_new_session=True)
            except OSError:
                pass
            return
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.err.code, -1)
        self.code_hint.set_text(T("Kopierat"))

    def key(self, _window, event):
        if event.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return False

    # Installing, exactly as Program does: the helper prints "percent<TAB>text" lines.
    def install(self):
        for b in (self.install_button, self.close_button):
            b.set_sensitive(False)
        self.progress.set_fraction(0)
        self.progress.show()
        self.status.set_text(T("Installerar …"))
        self.status.show()
        argv = catalog.helper_command("install", self.err.package)
        threading.Thread(target=self.run_helper, args=(argv,), daemon=True).start()

    def run_helper(self, argv):
        result = ("failed", T("Det gick inte att installera."))
        try:
            proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            for line in proc.stdout:
                step = catalog.progress_line(line)
                if step and step[0] == "progress":
                    GLib.idle_add(self.progress.set_fraction, step[1] / 100)
                elif step:
                    result = step
            if proc.wait() != 0 and result[0] == "done":
                result = ("failed", T("Det gick inte att installera."))
        except OSError as error:
            result = ("failed", str(error))
        GLib.idle_add(self.finished, result)

    def finished(self, result):
        if result[0] == "done":
            self.progress.set_fraction(1)
            self.status.set_text(T("Klart. Spelet startar."))
            if self.start:
                GLib.timeout_add(700, self.start_game)
            else:
                self.close_button.set_sensitive(True)
            return False
        self.status.set_text(result[1] or T("Det gick inte att installera."))
        self.install_button.set_label(T("Försök igen"))
        for b in (self.install_button, self.close_button):
            b.set_sensitive(True)
        return False

    def start_game(self):
        self.hide()
        self.start()
        self.destroy()
        return False


def show(err, start=None):
    """Show the message and wait until it is closed. start runs the game after an install."""
    GLib.set_prgname("se.klart.Spel")  # Frosted like KLART's other windows (wayfire.GLASS_VIEWS).
    use_style()
    window = GameMessage(err, start)
    window.connect("destroy", lambda *_: Gtk.main_quit())
    Gtk.main()


if __name__ == "__main__":  # A look at the window: python3 gamemessage.py
    sys.path.insert(0, str(Path(__file__).parent))
    import retro
    show(retro.Missing(T("{emulator} är programmet som spelar {system}-spel. Installera det här, eller med "
                         "kommandot nedan i en terminal.", emulator="VICE", system="Commodore 64"),
                       T("{system} behöver {emulator}", system="Commodore 64", emulator="VICE"),
                       "sudo apt install vice", "vice"))
