"""Inställningar → Bildskärm: each screen's resolution, and with several screens their scale,
placement and which are on, in KLART's own window instead of wdisplays. A new resolution or
placement shows at once and goes back by itself after screens.CONFIRM seconds unless it is kept,
so a screen that shows nothing is never left so. The logic is screens.py and display.py."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import P, T, add, box, button, label, mark, run_async, wallpaper_tint
from gi.repository import Gtk, GLib
import subprocess

import display
import screens
import xdg

PLACE_TEXT = {"right": "Till höger om {name}", "left": "Till vänster om {name}",
              "above": "Ovanför {name}", "below": "Under {name}"}


def read(run=subprocess.run):
    try:
        listed = run(["wlr-randr"], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return []
    return display.parse_wlr_randr(listed.stdout) if listed.returncode == 0 else []


def title(output):
    """The screen's own name where it gives one ("Dell U2414H"), else Inbyggd skärm or its port."""
    words = output.get("description", "").rsplit(" (", 1)[0].strip()
    if display.BUILT_IN.match(output["name"]):
        return T("Inbyggd skärm")
    return words if words and not words.startswith("Unknown") else output["name"]


def mode_label(choice, several_rates):
    _text, width, height, refresh, preferred = choice
    shown = f"{width} × {height}" + (f" · {refresh:.0f} Hz" if several_rates else "")
    return shown + (" " + T("(rekommenderad)") if preferred else "")


def fill(page):
    """True when the screens could be read and their rows are on the page."""
    outputs = read()
    if not outputs:
        return False
    holder = add(page.content, box(True, space=0))
    holder.outputs, holder.layout = outputs, screens.load(xdg.config())
    page.screens = holder
    several = len(outputs) > 1
    base = screens.first(outputs)
    for output in outputs:
        name = output["name"]
        entry = holder.layout.get(name, {})
        if several:
            page.section(title(output))
            page.content.get_children()[-1].inner = name
        offered = screens.choices(output)
        if offered:
            rates = len({c[3] for c in offered}) > 1 or len(offered) != len({(c[1], c[2]) for c in offered})
            combo = Gtk.ComboBoxText()
            for choice in offered:
                combo.append(choice[0], mode_label(choice, rates))
            now = entry.get("mode") or screens.current_mode(output)
            if not combo.set_active_id(now):
                same = [c[0] for c in offered if (c[1], c[2]) == (output["width"], output["height"])]
                combo.set_active_id(same[0] if same else offered[0][0])
            combo.get_accessible().set_name(T("Upplösning") + " " + title(output))
            combo.connect("changed", lambda c, n=name: c.get_active_id() and changed(page, holder, n, mode=c.get_active_id()))
            page.row("Upplösning", combo)
        else:
            page.row("Upplösning", label(f"{output['width']} × {output['height']}"))
        if several:
            scale = Gtk.ComboBoxText()
            for percent in display.CHOICES:
                scale.append(str(percent), display.label(percent))
            scale.set_active_id(str(entry.get("scale", P["scale"])))
            scale.get_accessible().set_name(T("Skala") + " " + title(output))
            scale.connect("changed", lambda c, n=name: changed(page, holder, n, confirm=False, scale=int(c.get_active_id())))
            page.row("Skala", scale)
            if output is not base:
                place = Gtk.ComboBoxText()
                for key in screens.PLACES:
                    place.append(key, T(PLACE_TEXT[key], name=title(base)))
                place.set_active_id(entry.get("place", "right"))
                place.get_accessible().set_name(T("Placering") + " " + title(output))
                place.connect("changed", lambda c, n=name: changed(page, holder, n, place=c.get_active_id()))
                page.row("Placering", place)
                on = Gtk.Switch(active=entry.get("enabled", output["enabled"]))
                on.get_accessible().set_name(T("Påslagen") + " " + title(output))
                on.connect("state-set", lambda _s, value, n=name: changed(page, holder, n, enabled=value) or False)
                page.row("Påslagen", on)
    return True


def changed(page, holder, name, confirm=True, **values):
    """A choice for one screen: shown at once. Scale is kept as it is; the rest asks to be kept."""
    if getattr(holder, "asking", None) is not None:
        return
    before = {key: dict(value) for key, value in holder.layout.items()}
    layout = {key: dict(value) for key, value in holder.layout.items()}
    layout.setdefault(name, {}).update(values)
    outputs = holder.outputs
    plans = screens.arrange(outputs, layout, P["scale"])
    calls = screens.commands(plans, outputs)
    back = [screens.Plan(o["name"], o["enabled"], screens.current_mode(o), o["x"], o["y"], o["scale"]) for o in outputs]

    def apply(work):
        for call in work:
            subprocess.run(call, capture_output=True, timeout=5)

    def kept():
        holder.layout = layout
        screens.save(xdg.config(), layout, plans)
        write_wayfire()
        GLib.idle_add(page.again)

    if not confirm:
        run_async(lambda: apply(calls), lambda _r: kept(), lambda _e: None)
        return
    run_async(lambda: apply(calls), lambda _r: ask(page, holder, kept, lambda: undo(page, holder, back, before)),
              lambda _e: None)


def undo(page, holder, back, before):
    """The screens as they were before the change."""
    def work():
        outputs = read()
        for call in screens.commands(back, outputs):
            subprocess.run(call, capture_output=True, timeout=5)
    holder.layout = before
    run_async(work, lambda _r: GLib.idle_add(page.again), lambda _e: None)


def write_wayfire():
    try:
        import wayfire
        wayfire.write(xdg.config() / "klart/wayfire.ini", P["dark"], wallpaper_tint(), P["glass"],
                      wayfire.pad(P), P["aside"])
    except OSError:
        pass  # Labwc, or the file could not be written: the desktop applies it at the next start.


def ask(page, holder, keep, revert):
    """Behåll or Ångra, at the top of the page, and back by itself after screens.CONFIRM seconds."""
    if holder.get_parent() is None:
        revert()
        return
    bar = mark(box(space=10, cls="setting"), "screen-confirm")
    words = add(bar, label("", raw=True), True)
    words.set_line_wrap(True)
    words.set_xalign(0)
    left = [screens.CONFIRM]

    def done(keep_it):
        if getattr(holder, "asking", None) is None:
            return
        GLib.source_remove(holder.asking)
        holder.asking = None
        bar.destroy()
        (keep if keep_it else revert)()

    def tick():
        if bar.get_parent() is None:  # The page was left: back as it was, and no more ticks.
            holder.asking = None
            revert()
            return False
        if left[0] <= 0:
            holder.asking = None
            bar.destroy()
            revert()
            return False
        words.set_text(T("Ser allt rätt ut? Annars går skärmen tillbaka om {n} sekunder.", n=left[0]))
        left[0] -= 1
        return True

    add(bar, mark(button("Ångra", lambda: done(False)), "quiet-action"))
    keep_button = add(bar, mark(button("Behåll", lambda: done(True)), "primary"))
    holder.pack_start(bar, False, False, 0)
    holder.reorder_child(bar, 0)
    tick()
    holder.asking = GLib.timeout_add_seconds(1, tick)
    bar.show_all()
    keep_button.grab_focus()
