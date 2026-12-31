"""KLART's first start: one quiet sheet, once per person, with the keys that open everything, the
desktop's own menu (a right-click on it, or Super + Esc) for whoever reaches for the mouse, and one
button, Öppna Sök: the first step is taken with it and not remembered. Esc or closing it leaves the
empty desktop. KLART's other languages are quiet words beside it, each in its own: whoever does not read
Swedish cannot look for the setting. Either way it does not come back by itself, but
Kom igång in the desktop's menu, Sök and Kortkommandon open it again. The keys come from
shortcuts.py, so the sheet and Kortkommandon never disagree. The desktop itself says nothing: it
is the picture and nothing else."""
from pathlib import Path

SEEN = "valkommen"  # In ~/.config/klart: the sheet has been closed once.
# wayfire.COMMANDS names, in this order. The menu last: without a panel it is where the mouse begins.
KEYS = ("search", "files", "terminal", "ai", "shortcuts", "menu")


def due(config, environ):
    """Show the sheet: not seen yet, and not switched off (KLART_WELCOME=0, for tests)."""
    return environ.get("KLART_WELCOME") != "0" and not (Path(config) / "klart" / SEEN).exists()


def seen(config):
    path = Path(config) / "klart" / SEEN
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("1\n")
    except OSError:
        pass


def rows():
    """[(keys, what)] for the keys, in the interface language: the same words as Kortkommandon.
    The menu says it opens with a right-click on the desktop too."""
    import shortcuts
    import wayfire
    from lang import T
    bindings = {name: key for name, key, _command in wayfire.COMMANDS}
    return [(shortcuts.key_text(bindings[name]),
             T(shortcuts.DESKTOP[name]) + (". " + T("Högerklick på skrivbordet visar den också.") if name == "menu" else ""))
            for name in KEYS]


def show(app, config):
    """The sheet itself (GTK). Seen once it is closed, by Öppna Sök, Esc or its close button: a sheet
    that never reached the person (the session ended first) comes again at the next start."""
    from widgets import T, add, box, button, glass, label, mark, quiet_titlebar
    from gi.repository import Gdk, Gtk
    import design
    import lang
    win = Gtk.Window(title=T("Välkommen till KLART"), application=app)
    glass(win)
    quiet_titlebar(win)  # The heading below says Välkommen till KLART; the title row would say it twice.
    win.set_resizable(False)  # As tall as the keys, no empty glass under the buttons.
    win.set_position(Gtk.WindowPosition.CENTER)
    column = box(True, space=12, cls="welcome")
    column.set_border_width(28)
    # 560 wide on the sheet itself: a window that cannot be resized ignores or widens a default size
    # once GTK draws its title bar (wider by GTK's shadow under Labwc).
    column.set_size_request(560, -1)
    win.add(column)
    add(column, label("Välkommen till KLART", "title"))
    intro = add(column, label("Det finns ingen panel. Allt nås med tangentbordet eller med högerklick på "
                              "skrivbordet, och det här räcker för att börja. Super är tangenten med "
                              "Windows-symbolen.", "small"))
    intro.set_line_wrap(True)
    intro.set_max_width_chars(56)
    intro.set_xalign(0)
    grid = add(column, Gtk.Grid(column_spacing=24, row_spacing=9, margin_top=design.VSPACE, margin_bottom=design.VSPACE))
    for n, (keys, what) in enumerate(rows()):
        cap = label(keys, raw=True)
        cap.get_style_context().add_class("keycap")
        cap.set_halign(Gtk.Align.START)
        grid.attach(cap, 0, n, 1, 1)
        text = label(what, raw=True)
        text.set_line_wrap(True)
        text.set_max_width_chars(40)
        text.set_xalign(0)
        grid.attach(text, 1, n, 1, 1)
    actions = add(column, box(space=8))

    def speak(code):
        """All of KLART in that language, and the sheet again in it."""
        if app.change(language=code):
            win.destroy()
            app.welcome()
    words = add(actions, box(space=4, cls="languages"), True)
    for code, name in lang.available():
        if code != lang.current():
            add(words, mark(button(name, lambda c=code: speak(c), raw=True), "quiet-action"))
    # One button. A model for the AI is offered where it is needed, the first time the AI is used.
    # Sök first and then the sheet away under it: the other way round the keyboard went to no one (Labwc).
    win.start = add(actions, mark(button("Öppna Sök", lambda: (app.asked(["search"]), win.destroy())), "primary"))
    win.connect("key-press-event", lambda _w, event: event.keyval == Gdk.KEY_Escape and (win.destroy() or True))
    win.connect("destroy", lambda _w: seen(config))
    win.show_all()
    win.start.grab_focus()
    return win
