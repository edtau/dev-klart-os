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
from urllib.parse import unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, CSS, P, add, box, button, follow, glass, label, message, style
import gi
gi.require_version("Vte", "2.91")
from gi.repository import Gtk, Gdk, Gio, GLib, Pango, Vte
import palette
from termopts import folder_title, parse

GLib.set_prgname("se.klart.Terminal")
HERE = Path(__file__).resolve().parent
HOME = Path.home()
BASHRC = HERE / "terminal-bashrc"
URL = r"\b(?:https?|ftp|file)://[^\s<>\"'()]+[^\s<>\"'().,;:!?]"
PCRE2_MULTILINE = 0x00000400
TERMINAL_CSS = b"""
vte-terminal { padding: 10px 14px; }
window.terminal notebook > header { padding: 2px 4px 0; }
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
    """One terminal with its own shell or command."""

    def __init__(self, win, cwd=None, command=(), hold=False, title=None):
        super().__init__()
        self.win, self.hold, self.fixed_title, self.pid, self.waiting = win, hold, title, None, False
        self.closing = False
        self.term = Vte.Terminal()
        self.term.set_scrollback_lines(10000)
        self.term.set_mouse_autohide(True)
        self.term.set_audible_bell(False)
        self.term.set_allow_hyperlink(True)
        self.term.set_cursor_shape(Vte.CursorShape.IBEAM)
        try:
            regex = Vte.Regex.new_for_match(URL, -1, PCRE2_MULTILINE)
            self.term.match_add_regex(regex, 0)
        except GLib.Error:
            pass
        self.term.connect("child-exited", self.exited)
        self.term.connect("current-directory-uri-changed", lambda *_: self.win.retitle())
        self.term.connect("window-title-changed", lambda *_: self.win.retitle())
        self.term.connect("button-press-event", self.pressed)
        self.term.connect("key-press-event", self.key)
        self.colours()
        scroll = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=self.term.get_vadjustment())
        scroll.get_style_context().add_class("overlay-indicator")
        add(self, self.term, True)
        add(self, scroll)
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
        alpha = palette.GLASS[P["dark"]]["reading"] if getattr(self.win, "klart_glass", False) and P["glass"] else 1.0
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

    def pressed(self, term, event):
        if event.button == 3:
            self.win.menu(self, event)
            return True
        if event.button == 1 and event.state & Gdk.ModifierType.CONTROL_MASK:
            link = term.hyperlink_check_event(event) if hasattr(term, "hyperlink_check_event") else None
            if not link:
                link, _tag = term.match_check_event(event)
            if link:
                Gtk.show_uri_on_window(self.win, link, Gtk.get_current_event_time())
                return True
        return False


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=T("Terminal"))
        glass(self)
        self.get_style_context().add_class("terminal")
        self.set_default_size(820, 500)
        self.set_icon_name("utilities-terminal")
        self.tabs = Gtk.Notebook(scrollable=True, show_border=False)
        self.tabs.set_show_tabs(False)
        self.tabs.connect("switch-page", lambda *_: GLib.idle_add(self.retitle))
        self.add(self.tabs)
        self.connect("delete-event", self.closing)
        self.connect("key-press-event", self.shortcut)

    def tab(self, cwd=None, command=(), hold=False, title=None):
        page = Tab(self, cwd, command, hold, title)
        head = box(space=7)
        head.set_size_request(130, -1)
        page.caption = add(head, label(page.title(), limit=18, raw=True), True)
        add(head, button("Stäng flik", lambda: self.ask_close_tab(page), glyph="×"))
        head.show_all()
        page.show_all()
        self.tabs.append_page(page, head)
        self.tabs.set_tab_reorderable(page, True)
        self.tabs.set_show_tabs(self.tabs.get_n_pages() > 1)
        self.tabs.set_current_page(self.tabs.page_num(page))
        page.term.grab_focus()
        self.retitle()
        return page

    def current(self):
        return self.tabs.get_nth_page(self.tabs.get_current_page())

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
        self.tabs.set_show_tabs(self.tabs.get_n_pages() > 1)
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
                       Gdk.KEY_a: lambda: page.term.select_all()}
            if key in actions:
                actions[key]()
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

    def menu(self, page, event):
        menu = Gtk.Menu()
        term = page.term
        items = [("Kopiera", term.get_has_selection(), lambda: term.copy_clipboard_format(Vte.Format.TEXT)),
                 ("Klistra in", True, term.paste_clipboard),
                 ("Markera allt", True, term.select_all),
                 (None, True, None),
                 ("Ny flik", True, lambda: self.tab(page.folder())),
                 ("Öppna mappen i Utforskaren", True,
                  lambda: Gio.Subprocess.new(["klart", "files", page.folder()], Gio.SubprocessFlags.NONE))]
        for title, enabled, action in items:
            if title is None:
                menu.append(Gtk.SeparatorMenuItem())
                continue
            item = Gtk.MenuItem(label=T(title))
            item.set_sensitive(enabled)
            item.connect("activate", lambda _i, a=action: a())
            menu.append(item)
        menu.show_all()
        menu.attach_to_widget(term, None)
        menu.popup_at_pointer(event)

    def restyle(self):
        for page in self.tabs.get_children():
            page.colours()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="se.klart.Terminal", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        screen = Gdk.Screen.get_default()
        Gtk.StyleContext.add_provider_for_screen(screen, CSS, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        own = Gtk.CssProvider()
        own.load_from_data(TERMINAL_CSS)
        Gtk.StyleContext.add_provider_for_screen(screen, own, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        style()
        follow(lambda: [win.restyle() for win in self.get_windows() if isinstance(win, Window)])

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
