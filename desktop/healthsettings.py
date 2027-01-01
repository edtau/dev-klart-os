"""Datorns hälsa in the windows: the section in Inställningar → System, and the small round button
on Hem in Utforskaren that lights when KLART can make something better.

Check the computer, do the safe things, ask the AI, or copy a prompt for Claude that improves
KLART OS for computers like this one."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, P, HOME, add, box, button, label, launch, message, run_async
from gi.repository import Gtk, Gdk, GLib
import health


def prefs():
    return {key: P[key] for key in ("glass", "index_files", "ai_text", "ai_code")}


def gather(chosen):
    """In a worker thread: facts and findings. chosen is read from P beforehand, in the main thread."""
    facts = health.collect(prefs=chosen)
    return facts, health.findings(facts)


def fill(page):
    page.section("Datorns hälsa")
    note = add(page.content, label("KLART tittar på minne, disk, uppstart, värme och fel, och tänder en rund "
                                   "knapp på Hem när något kan bli bättre. Rapporten stannar på datorn tills du "
                                   "själv kopierar den.", "small"))
    note.set_line_wrap(True)
    note.set_max_width_chars(52)
    page.health_button = button("Kontrollera", lambda: check(page))
    page.row("Kontrollera datorn", page.health_button)
    page.row("Prova fönster, ljud och tangenter", button("Prova datorn", lambda: launch(page.win, "klart", "prov")))
    page.health = add(page.content, box(True, space=7))


def check(page):
    page.health_button.set_sensitive(False)
    page.health_button.set_label(T("Kontrollerar …"))
    chosen = prefs()
    run_async(lambda: gather(chosen), lambda result: show(page, *result),
              lambda err: show(page, None, [], str(err)))


def rows(container, found, act, width=40):
    """One line per finding, the important first, with KLART's button where it can do it itself."""
    for item in sorted(found, key=lambda item: not item.important):
        row = add(container, box(space=10, cls="setting"))
        column = add(row, box(True, space=2), True)
        column.set_valign(Gtk.Align.CENTER)
        line = add(column, box(space=10))
        text = label(item.text, raw=True)
        if item.important:  # A small dot in the warning colour, not a heavy black bullet.
            dot = add(line, label("●", "important", raw=True))
            dot.get_accessible().set_name(T("Viktigt"))
            for part in (dot, text):  # On the text's own first line, beside a button or not.
                part.set_valign(Gtk.Align.BASELINE)
        add(line, text, True)
        text.set_line_wrap(True)
        text.set_max_width_chars(width)
        if item.details:  # What takes the memory, the slowest services: under the line, quieter.
            more = add(column, label("\n".join(item.details), "small", raw=True))
            more.set_margin_start(16)
            more.set_selectable(True)
        if item.action:
            done = add(row, button(health.ACTIONS[item.action], lambda i=item: act(i)))
            done.set_valign(Gtk.Align.CENTER)


def show(page, facts, found, error=None):
    if page.health.get_parent() is None:  # Another section was opened meanwhile.
        return
    page.health_button.set_sensitive(True)
    page.health_button.set_label(T("Kontrollera igen"))
    for child in page.health.get_children():
        child.destroy()
    if error:
        add(page.health, label(T("Kontrollen kunde inte göras: {err}", err=error), "small", raw=True))
        page.health.show_all()
        return
    seen = getattr(page.win.app, "health_seen", None)
    if seen:
        seen(facts, found)  # The round button on Hem follows what was just found.
    if not found:
        add(page.health, label("Allt ser bra ut. Inget behöver göras.", "small"))
    rows(page.health, found, lambda item: act_on(page.win, item, lambda: check(page)))
    report = health.report(facts, found)
    if found:  # With nothing to do, nothing to ask about: no buttons, the report is still there.
        actions = add(page.health, box(space=8))
        add(actions, button("Fråga AI", lambda: ask_ai(page.win, report)))
        prompt = health.claude_prompt(report)
        copy = add(actions, button("Kopiera prompt för Claude", lambda: copied(copy, prompt)))
        copy.set_tooltip_text(T("Klistra in i Claude med förrådet edtau/dev-klart-os. Ändringen kommer till "
                                "datorn med klart-update när den ligger på main."))
    shown = add(page.health, Gtk.Expander(label=T("Visa rapporten")))
    text = label(report, "small", raw=True)
    text.set_selectable(True)
    text.set_line_wrap(True)
    text.set_max_width_chars(52)
    shown.add(text)
    page.health.show_all()


def act_on(win, item, after):
    """One of KLART's safe actions, then after() to look again."""
    if item.action == "glass_off":
        win.app.change(glass=False)
    elif item.action == "ai_recommended":
        win.app.change(ai_text="", ai_code="")
    elif item.action == "restart":
        launch(win, "klart", "power")
        return
    elif item.action == "desktop_log":  # The desktop's own log, where klart-vakt writes why it restarted.
        import termopts
        launch(win, termopts.terminal(), "--hold", "klart", "logg")
        return
    elif item.action == "service_log":
        import termopts
        launch(win, *health.status_command(item.units, termopts.terminal()))
        return
    elif item.action == "clear_thumbnails":
        run_async(health.clear_thumbnails, lambda freed: after(), lambda err: message(win, str(err)))
        return
    elif item.action == "empty_trash":
        if not message(win, T("Töm papperskorgen? Allt i den raderas för alltid."), True):
            return
        run_async(health.empty_trash, lambda n: after(), lambda err: message(win, str(err)))
        return
    after()


def ask_ai(win, report):
    """Hand the report to the local AI with a question, in the writing mode."""
    try:
        health.save_report(report)
    except OSError as err:
        message(win, str(err))
        return
    launch(win, "klart", "ai", "halsa")


def copied(widget, text):
    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    clipboard.set_text(text, -1)
    clipboard.store()
    widget.set_label(T("Kopierat"))
    GLib.timeout_add(1800, lambda: widget.set_label(T("Kopiera prompt för Claude")) and False)


# ---------------------------------------------------------------------------- the round button on Hem
def dot(folder):
    """The small round button in Utforskaren's bar. Shown only on Hem, and only while the session
    has something to offer (Session.health)."""
    item = Gtk.Button()
    item.get_style_context().add_class("health-dot")
    item.set_valign(Gtk.Align.CENTER)
    item.set_no_show_all(True)  # show_all must not light it.
    item.get_accessible().set_name(T("Datorns hälsa"))
    item.connect("clicked", lambda *_: offer(folder, item))
    return item


def light(folder, item):
    offered = getattr(folder.win.app, "health", [])
    on = bool(offered) and folder.history.path == HOME
    if on:
        item.set_tooltip_text(T("Datorns hälsa: {n} förslag", n=len(offered)))
    item.set_visible(on)


def offer(folder, item):
    """What the round button opens: the suggestions with their buttons, all of it in Inställningar,
    or Dölj."""
    app, win = folder.win.app, folder.win
    pop = Gtk.Popover(relative_to=item)
    pop.get_style_context().add_class("health-offer")
    inner = box(True, space=6)
    inner.set_border_width(14)
    pop.add(inner)
    add(inner, label("Datorns hälsa", "section"))

    def again():
        pop.popdown()
        app.check_health()
    rows(inner, app.health, lambda finding: act_on(win, finding, again), width=34)
    actions = add(inner, box(space=8))
    add(actions, button("Visa allt", lambda: (pop.popdown(), everything(win))))
    add(actions, button("Dölj", lambda: (pop.popdown(), app.hide_health())))
    inner.show_all()
    pop.popup()
    folder.health_offer = pop  # For the probe.


def everything(win):
    """Inställningar → System with what the last check found, without checking twice."""
    win.settings()
    page = win.current()
    page.select("System")
    facts, found = win.app.health_facts, win.app.health_found
    if facts is not None:
        show(page, facts, found)
    else:
        check(page)
