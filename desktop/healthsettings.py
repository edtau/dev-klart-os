"""Inställningar → System → Datorns hälsa: check the computer, do the safe things, ask the AI,
or copy a prompt for Claude that improves KLART OS for computers like this one."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, P, add, box, button, label, launch, mark, message, run_async
from gi.repository import Gtk, Gdk, GLib
import health



def fill(page):
    add(page.content, label("Datorns hälsa", "section"))
    note = add(page.content, label("KLART tittar på minne, disk, uppstart, värme och fel. Rapporten stannar på "
                                   "datorn tills du själv kopierar den.", "small"))
    note.set_line_wrap(True)
    note.set_max_width_chars(52)
    page.health_button = button("Kontrollera", lambda: check(page))
    page.row("Kontrollera datorn", page.health_button)
    page.health = add(page.content, box(True, space=7))


def check(page):
    page.health_button.set_sensitive(False)
    page.health_button.set_label(T("Kontrollerar …"))
    prefs = {key: P[key] for key in ("glass", "index_files", "ai_text", "ai_code")}
    run_async(lambda: _gather(prefs), lambda result: show(page, *result),
              lambda err: show(page, None, [], str(err)))


def _gather(prefs):
    facts = health.collect(prefs=prefs)
    found = health.findings(facts)
    return facts, found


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
    found = sorted(found, key=lambda item: not item.important)
    if not found:
        add(page.health, label("Allt ser bra ut. Inget behöver göras.", "small"))
    for item in found:
        row = add(page.health, box(space=10, cls="setting"))
        column = add(row, box(True, space=2), True)
        column.set_valign(Gtk.Align.CENTER)
        text = add(column, label(("● " if item.important else "") + item.text, raw=True))
        text.set_line_wrap(True)
        text.set_max_width_chars(40)
        if item.details:  # What takes the memory, the slowest services: under the line, quieter.
            more = add(column, label("\n".join(item.details), "small", raw=True))
            more.set_margin_start(16)
            more.set_selectable(True)
        if item.action:
            act = add(row, button(health.ACTIONS[item.action], lambda i=item: act_on(page, i)))
            act.set_valign(Gtk.Align.CENTER)
    report = health.report(facts, found)
    actions = add(page.health, box(space=8))
    add(actions, button("Fråga AI", lambda: ask_ai(page, report)))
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


def act_on(page, item):
    if item.action == "glass_off":
        page.win.app.change(glass=False)
    elif item.action == "ai_recommended":
        page.win.app.change(ai_text="", ai_code="")
    elif item.action == "restart":
        launch(page.win, "klart", "power")
        return
    elif item.action == "clear_thumbnails":
        run_async(health.clear_thumbnails, lambda freed: check(page), lambda err: message(page.win, str(err)))
        return
    elif item.action == "empty_trash":
        if not message(page.win, T("Töm papperskorgen? Allt i den raderas för alltid."), True):
            return
        run_async(health.empty_trash, lambda n: check(page), lambda err: message(page.win, str(err)))
        return
    check(page)


def ask_ai(page, report):
    """Hand the report to the local AI with a question, in the writing mode."""
    try:
        health.save_report(report)
    except OSError as err:
        message(page.win, str(err))
        return
    launch(page.win, "klart", "ai", "halsa")


def copied(widget, text):
    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    clipboard.set_text(text, -1)
    clipboard.store()
    widget.set_label(T("Kopierat"))
    GLib.timeout_add(1800, lambda: widget.set_label(T("Kopiera prompt för Claude")) and False)
