"""KLART's first start: one quiet sheet, once per person, with the keys that open everything, the
desktop's own menu (a right-click on it, or Super + Esc) for whoever reaches for the mouse, and
Hämta AI-modell nu. Esc, Börja or closing it is enough; then it does not come back by itself, but
Kom igång in the desktop's menu, Sök and Kortkommandon open it again. The keys come from
shortcuts.py, so the sheet and Kortkommandon never disagree.

Until Sök and the menu have been used a few times, a quiet line on the empty desktop says how to
begin (ui.Backdrop): a new person is never left on a clean desktop with nothing to go on."""
import json
from pathlib import Path

SEEN = "valkommen"  # In ~/.config/klart: the sheet has been closed once.
USED = "vagledning.json"  # In ~/.local/state/klart: how often Sök and the menu have been opened.
ENOUGH = 3  # Each used this many times: the line on the desktop has done its work.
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


def counts(state):
    try:
        found = json.loads((Path(state) / "klart" / USED).read_text())
        return {name: int(found.get(name, 0)) for name in ("search", "menu")}
    except (OSError, ValueError, TypeError, AttributeError):
        return {"search": 0, "menu": 0}


def used(state, name):
    """Sök or the desktop's menu opened once more. Stops counting once the line is gone."""
    found = counts(state)
    if found[name] >= ENOUGH:
        return
    found[name] += 1
    path = Path(state) / "klart" / USED
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        from model import write_atomic
        write_atomic(path, json.dumps(found) + "\n")
    except OSError:
        pass


def hinting(state):
    """The line on the desktop: until both Sök and the menu have been opened ENOUGH times."""
    return min(counts(state).values()) < ENOUGH


def hint():
    """The line itself, in the interface language, with the key Sök has."""
    import shortcuts
    import wayfire
    from lang import T
    key = {name: key for name, key, _command in wayfire.COMMANDS}["search"]
    return T("{key} söker · Högerklick visar menyn", key=shortcuts.key_text(key))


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
    """The sheet itself (GTK). Seen once it is closed, by Börja, Esc or its close button: a sheet
    that never reached the person (the session ended first) comes again at the next start."""
    from widgets import T, add, box, button, glass, label, launch, mark, quiet_titlebar
    from gi.repository import Gdk, Gtk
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
    grid = add(column, Gtk.Grid(column_spacing=24, row_spacing=9))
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
    actions.set_halign(Gtk.Align.END)
    # One clear button, Börja; fetching the AI model is offered as a word beside it.
    win.fetch = add(actions, mark(button("Hämta AI-modell nu", lambda: (launch(win, "klart", "ai", "hamta"),
                                                                       win.destroy())), "quiet-action"))
    win.start = add(actions, mark(button("Börja", win.destroy), "primary"))
    win.connect("key-press-event", lambda _w, event: event.keyval == Gdk.KEY_Escape and (win.destroy() or True))
    win.connect("destroy", lambda _w: seen(config))
    win.show_all()
    win.start.grab_focus()
    return win
