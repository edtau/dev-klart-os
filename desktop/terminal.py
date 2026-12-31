"""Terminal: KLART's own terminal. Super + T.

GTK 3 and VTE, the same as KLART's other windows: KLART's title bar ("Projekt · Terminal"),
its palette light or dark with the desktop, frosted glass where Wayfire blurs, JetBrains Mono
for the text, a quiet prompt, and tabs that show only when there is more than one.

  klart-terminal [--working-directory=MAPP] [--title=TITEL] [--hold] [KOMMANDO [ARGUMENT …]]

The options are foot's, so KLART can start either. With --hold the window stays after the
command, until Enter, so a result can be read (the store's installs, the hardware check).
"""
import os
from pathlib import Path
import sys
import time
from urllib.parse import unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, P, CombinedHeader, Sheet, add, box, button, follow, glass, label, mark, menu, message, use_style, wallpaper_extremes
import gi
gi.require_version("Vte", "2.91")
from gi.repository import Gtk, Gdk, Gio, GLib, Pango, Vte
import design
import palette
import termopts
from termopts import folder_title, parse

GLib.set_prgname("se.klart.Terminal")
HERE = Path(__file__).resolve().parent
HOME = Path.home()
BASHRC = HERE / "terminal-bashrc"
URL = r"\b(?:https?|ftp|file)://[^\s<>\"'()]+[^\s<>\"'().,;:!?]"
PCRE2_MULTILINE = 0x00000400
PCRE2_CASELESS = 0x00000008
TERMINAL_CSS = b"""
vte-terminal { padding: 10px 14px; }
window.terminal notebook > header { padding: 2px 4px 0; }
window.terminal .finder { padding: 4px 10px; border-top: 1px solid alpha(currentColor, 0.15); }
window.terminal label.done-dot { color: @mark; font-size: %dpx; }
window.terminal.see-through, window.terminal.see-through.background,
window.terminal.see-through notebook, window.terminal.see-through notebook > stack { background: transparent; }
window.terminal.see-through .finder { background: alpha(@paper, 0.96); }
window.terminal.see-through scrollbar, window.terminal.see-through scrollbar trough { background: transparent; border: 0; }
"""


def rgba(color, alpha=1.0):
    value = Gdk.RGBA()
    value.parse("#" + color.lstrip("#"))
    value.alpha = alpha
    return value


def shell():
    try:
        import pwd
        return pwd.getpwuid(os.getuid()).pw_shell or "/bin/bash"
    except (KeyError, ImportError):
        return os.environ.get("SHELL", "/bin/bash")


class Tab(Gtk.Box):
    """One terminal with its own shell or command, and a thin search line under it."""

    def __init__(self, win, cwd=None, command=(), hold=False, title=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win, self.hold, self.fixed_title, self.pid, self.waiting = win, hold, title, None, False
        self.closing, self.finished, self.path_tag = False, termopts.Finished(), None
        self.term = Vte.Terminal()
        self.term.set_scrollback_lines(10000)
        self.term.set_mouse_autohide(True)
        self.term.set_audible_bell(False)
        self.term.set_allow_hyperlink(True)
        self.term.set_cursor_shape(Vte.CursorShape.IBEAM)
        try:
            regex = Vte.Regex.new_for_match(URL, -1, PCRE2_MULTILINE)
            self.term.match_add_regex(regex, 0)
            # Ctrl + click on a path opens it in Utforskaren (termopts.PATH).
            self.path_tag = self.term.match_add_regex(Vte.Regex.new_for_match(termopts.PATH, -1, PCRE2_MULTILINE), 0)
        except GLib.Error:
            pass
        self.term.connect("child-exited", self.exited)
        self.term.connect("current-directory-uri-changed", lambda *_: self.win.retitle())
        self.term.connect("window-title-changed", lambda *_: self.win.retitle())
        self.term.connect("button-press-event", self.pressed)
        self.term.connect("key-press-event", self.key)
        self.colours()
        # The scroll bar lies over the terminal's right edge, so a see-through background is one
        # even surface to the window's edge.
        scroll = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=self.term.get_vadjustment())
        scroll.get_style_context().add_class("overlay-indicator")
        scroll.set_halign(Gtk.Align.END)
        row = Gtk.Overlay()
        row.add(self.term)
        row.add_overlay(scroll)
        add(self, row, True)
        # Ctrl + Shift + F: a thin line at the bottom that searches what the terminal has shown.
        self.finder = add(self, box(space=8, cls="finder"))
        self.finder.set_no_show_all(True)
        self.needle = add(self.finder, Gtk.SearchEntry(), True)
        self.needle.set_placeholder_text(T("Sök i terminalen · Enter äldre · Shift + Enter nyare"))
        self.needle.get_accessible().set_name(T("Sök i terminalen"))
        self.needle.connect("search-changed", lambda *_: self.search(-1, again=True))
        self.needle.connect("activate", lambda *_: self.search(-1))
        self.needle.connect("key-press-event", self.finder_key)
        self.found = add(self.finder, label("", "small", raw=True))
        for widget in (self.needle, self.found):
            widget.show()
        self.cwd = str(Path(cwd).expanduser()) if cwd and Path(cwd).expanduser().is_dir() else str(HOME)
        user = shell()
        if command:
            argv = list(command)
        elif Path(user).name == "bash" and BASHRC.is_file():
            argv = [user, "--rcfile", str(BASHRC)]  # Your ~/.bashrc, then KLART's quiet prompt.
        else:
            argv = [user]
        env = ["KLART_TERMINAL=1", "COLORTERM=truecolor"]
        self.term.spawn_async(Vte.PtyFlags.DEFAULT, self.cwd, argv, env, GLib.SpawnFlags.SEARCH_PATH,
                              None, None, -1, None, self.spawned, None)

    def spawned(self, term, pid, error, *_):
        if error is not None or pid == -1:
            text = T("Kunde inte starta: {err}", err=getattr(error, "message", str(error)))
            term.feed((text + "\r\n").encode())
            return
        self.pid = pid

    def colours(self):
        c = palette.terminal(P["dark"])
        behind = wallpaper_extremes()
        sheet = self.win.sheet.shown  # Maximised on a big screen: the sheet hides what lies behind.
        glass = getattr(self.win, "klart_glass", False) and P["glass"] and not sheet
        alpha = palette.glass_layers(P["dark"], behind)["reading"] if glass else 1.0
        if P["terminal_glass"] and not sheet:
            # The contrast guard: as see-through as the picture behind allows for AA text.
            alpha = palette.terminal_alpha(P["dark"], min(alpha, palette.TERMINAL_SEE_THROUGH[P["dark"]]), behind)
        ansi = [rgba(c[f"regular{n}"]) for n in range(8)] + [rgba(c[f"bright{n}"]) for n in range(8)]
        self.term.set_colors(rgba(c["foreground"]), rgba(c["background"], alpha), ansi)
        self.term.set_color_cursor(rgba(c["cursor"]))
        self.term.set_color_cursor_foreground(rgba(c["background"]))
        self.term.set_color_highlight(rgba(c["selection-background"]))
        self.term.set_color_highlight_foreground(rgba(c["selection-foreground"]))
        self.term.set_font(Pango.FontDescription(f"{palette.MONO} 11"))
        self.term.set_cursor_blink_mode(Vte.CursorBlinkMode.SYSTEM if P["motion"] else Vte.CursorBlinkMode.OFF)

    def folder(self):
        uri = self.term.get_current_directory_uri()
        if uri:
            path = unquote(urlparse(uri).path)
            if path:
                return path
        return self.cwd

    def title(self):
        if self.fixed_title:
            return self.fixed_title
        return folder_title(self.folder(), HOME)

    def busy(self):
        """True while a program other than the shell runs in the foreground (a copy, an editor)."""
        pty = self.term.get_pty()
        if pty is None or self.pid is None:
            return False
        try:
            return os.tcgetpgrp(pty.get_fd()) != self.pid
        except OSError:
            return False

    def exited(self, term, status):
        self.pid = None
        if self.closing:  # The tab is being closed: its shell ends with it, nothing more to do.
            return
        if self.hold:
            text = T("Klart. Tryck Enter för att stänga.")
            term.feed(("\r\n\x1b[2m" + text + "\x1b[0m").encode())
            self.waiting = True
            return
        self.win.close_tab(self)

    def key(self, term, event):
        if self.waiting and event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Escape):
            self.win.close_tab(self)
            return True
        return False

    # ------------------------------------------------------------------ Sök
    def open_find(self):
        self.finder.show()
        self.needle.grab_focus()
        self.needle.select_region(0, -1)

    def close_find(self):
        self.finder.hide()
        try:
            self.term.search_set_regex(None, 0)
        except TypeError:
            pass
        self.term.unselect_all()
        self.term.grab_focus()

    def finder_key(self, entry, event):
        k = event.keyval
        if k == Gdk.KEY_Escape:
            self.close_find()
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and event.state & Gdk.ModifierType.SHIFT_MASK:
            self.search(1)
        elif k == Gdk.KEY_Up:
            self.search(-1)
        elif k == Gdk.KEY_Down:
            self.search(1)
        else:
            return False
        return True

    def search(self, direction, again=False):
        """-1 finds the next older match, 1 the next newer, from the bottom up as you read back."""
        text = self.needle.get_text()
        if not text:
            self.found.set_text("")
            return False
        if again or self.term.search_get_regex() is None:
            self.term.search_set_regex(Vte.Regex.new_for_search(termopts.search_pattern(text), -1,
                                                                PCRE2_MULTILINE | PCRE2_CASELESS), 0)
            self.term.search_set_wrap_around(True)
            self.term.unselect_all()
        hit = self.term.search_find_previous() if direction < 0 else self.term.search_find_next()
        self.found.set_text("" if hit else T("Hittades inte"))
        return hit

    # ------------------------------------------------------------------ the AI and Utforskaren
    def selected_text(self):
        term = self.term
        if not term.get_has_selection():
            return ""
        if hasattr(term, "get_text_selected"):
            return term.get_text_selected(Vte.Format.TEXT) or ""
        return ""

    def explain(self):
        """Förklara med AI: the selected text, the folder, the code model, a thread of its own."""
        argument = termopts.explain_argument(self.selected_text())
        if argument:
            launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.NONE)
            launcher.set_cwd(self.folder())
            launcher.spawnv(["klart", "ai", argument])
        return argument

    def pressed(self, term, event):
        if event.button == 3:
            self.win.menu(self, event)
            return True
        if event.button == 1 and event.state & Gdk.ModifierType.CONTROL_MASK:
            link = term.hyperlink_check_event(event) if hasattr(term, "hyperlink_check_event") else None
            tag = None
            if not link:
                link, tag = term.match_check_event(event)
            if link and tag is not None and tag == self.path_tag:
                return self.open_path(link)
            if link:
                Gtk.show_uri_on_window(self.win, link, Gtk.get_current_event_time())
                return True
        return False

    def open_path(self, text):
        """Ctrl + click on a path: its folder in Utforskaren. Nothing for a path that is not there."""
        target = termopts.path_target(text, self.folder())
        if target is None:
            return False
        Gio.Subprocess.new(["klart", "files", str(termopts.folder_of(target))], Gio.SubprocessFlags.NONE)
        return True

    def done(self, on):
        """The small dot in a background tab whose long command has finished."""
        if getattr(self, "dot", None) is not None:
            self.dot.set_visible(on)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=T("Terminal"))
        glass(self)
        if not getattr(self, "klart_glass", False):
            # See-through needs a window that can be: chosen once, before it is shown, so the
            # setting can then be turned on and off while the terminal is open (restyle).
            visual = self.get_screen().get_rgba_visual()
            if visual is not None:
                self.set_visual(visual)
        self.get_style_context().add_class("terminal")
        mark(self, "see-through", P["terminal_glass"])
        self.set_default_size(820, 500)
        self.set_icon_name("utilities-terminal")
        self.tabs = Gtk.Notebook(scrollable=True, show_border=False)
        self.tabs.set_show_tabs(False)
        self.tabs.connect("switch-page", lambda *_: GLib.idle_add(self.retitle))
        # KLART LUFT 2.0: the same combined header as KLART's other windows, here with only the
        # folder and Terminal in the middle and the window's own controls.
        column = box(True)
        self.header = add(column, CombinedHeader(self))
        add(column, self.tabs, True)
        self.sheet = Sheet(self, column, design.WIDE, changed=self.restyle)
        self.connect("delete-event", self.closing)
        self.connect("key-press-event", self.shortcut)
        self.tabs.connect("switch-page", lambda _n, page, _i: page.done(False))
        watcher = GLib.timeout_add_seconds(1, self.watch)
        self.connect("destroy", lambda *_: GLib.source_remove(watcher))

    def watch(self):
        """Once a second: a long command that ended in a tab you are not looking at gets a dot."""
        now, current = time.monotonic(), self.current()
        for page in self.tabs.get_children():
            if page.finished.update(page.busy(), now) and page is not current:
                page.done(True)
        return True

    def tab(self, cwd=None, command=(), hold=False, title=None):
        page = Tab(self, cwd, command, hold, title)
        head = box(space=7)
        head.set_size_request(130, -1)
        page.dot = add(head, label("●", "done-dot", raw=True))
        page.dot.get_accessible().set_name(T("Klart"))
        page.dot.set_no_show_all(True)
        page.caption = add(head, label(page.title(), limit=18, raw=True), True)
        add(head, button("Stäng flik", lambda: self.ask_close_tab(page), glyph="×"))
        head.show_all()
        page.show_all()
        self.tabs.append_page(page, head)
        self.tabs.set_tab_reorderable(page, True)
        self.tabbed()
        self.tabs.set_current_page(self.tabs.page_num(page))
        page.term.grab_focus()
        self.retitle()
        return page

    def current(self):
        return self.tabs.get_nth_page(self.tabs.get_current_page())

    def tabbed(self):
        """The tab row appears with the second tab, and then names each folder itself: the header
        says the program's name no more, as in Utforskaren (KLART LUFT: each thing once)."""
        tabs = self.tabs.get_n_pages() > 1
        self.tabs.set_show_tabs(tabs)
        name = getattr(self.header, "app", None)
        if name is not None:
            name.set_no_show_all(True)
            name.set_visible(not tabs)

    def retitle(self):
        for page in self.tabs.get_children():
            page.caption.set_text(page.title())
        page = self.current()
        if page is not None:
            self.set_title(page.title() + " · " + T("Terminal"))
        return False

    def close_tab(self, page):
        if self.tabs.get_n_pages() <= 1:
            self.destroy()
            return
        page.closing = True  # Its shell ends with it; that must not close the window too.
        number = self.tabs.page_num(page)
        if number >= 0:
            self.tabs.remove_page(number)
        page.destroy()
        self.tabbed()
        self.retitle()

    def closing(self, *_):
        running = [page for page in self.tabs.get_children() if page.busy()]
        if running and not message(self, T("Ett program körs fortfarande i terminalen. Stäng ändå?"), True):
            return True
        return False

    def ask_close_tab(self, page):
        if page.busy() and not message(self, T("Ett program körs fortfarande i fliken. Stäng ändå?"), True):
            return
        self.close_tab(page)

    def zoom(self, step):
        for page in self.tabs.get_children():
            scale = 1.0 if step == 0 else min(3.0, max(0.5, page.term.get_font_scale() + step))
            page.term.set_font_scale(scale)

    def shortcut(self, _win, event):
        ctrl = event.state & Gdk.ModifierType.CONTROL_MASK
        shift = event.state & Gdk.ModifierType.SHIFT_MASK
        key = Gdk.keyval_to_lower(event.keyval)
        page = self.current()
        if ctrl and shift:
            actions = {Gdk.KEY_c: lambda: page.term.copy_clipboard_format(Vte.Format.TEXT),
                       Gdk.KEY_v: lambda: page.term.paste_clipboard(),
                       Gdk.KEY_t: lambda: self.tab(page.folder()),
                       Gdk.KEY_w: lambda: self.ask_close_tab(page),
                       Gdk.KEY_n: lambda: self.get_application().window(page.folder()),
                       Gdk.KEY_a: lambda: page.term.select_all(),
                       Gdk.KEY_f: page.open_find}
            if key in actions:
                actions[key]()
                return True
        if key == Gdk.KEY_Menu:
            self.menu(page)
            return True
        if ctrl and key in (Gdk.KEY_Page_Down, Gdk.KEY_Page_Up):
            self.tabs.set_current_page((self.tabs.get_current_page() + (1 if key == Gdk.KEY_Page_Down else -1))
                                       % self.tabs.get_n_pages())
            return True
        if ctrl and key in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
            self.zoom(0.1)
            return True
        if ctrl and key in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            self.zoom(-0.1)
            return True
        if ctrl and key in (Gdk.KEY_0, Gdk.KEY_KP_0):
            self.zoom(0)
            return True
        return False

    def menu(self, page, event=None):
        """On a right-click, or with the Menu key. Shift + F10 is left to the programs in the terminal."""
        term = page.term
        marked = term.get_has_selection()
        return menu(term, [
            ("Kopiera   Ctrl + Shift + C", (lambda: term.copy_clipboard_format(Vte.Format.TEXT)) if marked else None),
            ("Klistra in   Ctrl + Shift + V", term.paste_clipboard),
            ("Markera allt   Ctrl + Shift + A", term.select_all),
            ("Sök   Ctrl + Shift + F", page.open_find),
            None,
            ("Förklara med AI", page.explain if marked else None),
            None,
            ("Ny flik   Ctrl + Shift + T", lambda: self.tab(page.folder())),
            ("Öppna mappen i Utforskaren",
             lambda: Gio.Subprocess.new(["klart", "files", page.folder()], Gio.SubprocessFlags.NONE))], event)

    def restyle(self):
        mark(self, "see-through", P["terminal_glass"] and not self.sheet.shown)
        for page in self.tabs.get_children():
            page.colours()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="se.klart.Terminal", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        use_style()
        own = Gtk.CssProvider()
        own.load_from_data(TERMINAL_CSS % design.TYPE["dot"])
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), own, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        follow(lambda: [win.restyle() for win in self.get_windows() if isinstance(win, Window)])
        # Another window, asked for by the desktop (ui.Session.terminal) with the folder it opens in.
        another = Gio.SimpleAction.new("window", GLib.VariantType.new("s"))
        another.connect("activate", lambda _a, folder: self.window(folder.get_string()))
        self.add_action(another)

    def window(self, cwd=None, command=(), hold=False, title=None):
        win = Window(self)
        win.tab(cwd, command, hold, title)
        win.show_all()
        win.present()
        return win

    def do_command_line(self, line):
        options = parse(line.get_arguments()[1:])
        cwd = options["cwd"] or line.get_cwd() or str(HOME)
        if not Path(cwd).is_absolute():
            cwd = str(Path(line.get_cwd() or HOME) / cwd)
        self.window(cwd, options["command"], options["hold"], options["title"])
        return 0


if __name__ == "__main__":
    sys.exit(App().run(sys.argv))
