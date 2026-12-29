"""Inställningar → Nätverk: Wi-Fi in KLART's own window instead of nmtui in a terminal. The
networks in reach, strongest first, each one row: a click joins it, a saved one has Glöm under the
pointer, a secured new one asks for its password in KLART's own field. nmcli runs beside the
window (run_async), so the page never waits on the radio. The logic is wifi.py."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, add, box, button, label, mark, run_async
from gi.repository import Gtk, GLib
import wifi


def fill(page):
    """page is the Settings tab. The Wi-Fi rows come when nmcli has answered."""
    holder = add(page.content, box(True, space=2, cls="wifi"))
    waiting = add(holder, label("Söker efter nätverk …", "small"))
    waiting.set_xalign(0)
    run_async(wifi.available, lambda state: shown(page, holder, state), lambda _e: shown(page, holder, None))
    return holder


def gone(holder):
    return holder.get_parent() is None  # The page was left, or built anew, while nmcli worked.


def clear(holder):
    for child in holder.get_children():
        child.destroy()


def note(holder, text):
    item = add(holder, label(text, "small"))
    item.set_line_wrap(True)
    item.set_max_width_chars(52)
    item.set_xalign(0)
    return item


def shown(page, holder, state):
    if gone(holder):
        return
    clear(holder)
    if state is None:
        note(holder, "NetworkManager svarar inte, så nätverken kan inte visas här.")
    elif state == "none":
        note(holder, "Datorn har inget Wi-Fi. Trådbundet nät ansluts av sig självt.")
    else:
        row = add(holder, box(space=10, cls="setting"))
        add(row, label("Wi-Fi"), True)
        radio = add(row, Gtk.Switch(active=state == "wifi", valign=Gtk.Align.CENTER))
        radio.get_accessible().set_name("Wi-Fi")
        radio.connect("state-set", lambda _s, on: switched(page, holder, on))
        row.words = "wi-fi wifi " + T("Nätverk").casefold()
        if state == "wifi":
            holder.list = add(holder, box(True, space=0))
            searching(holder)
            again = add(holder, mark(button("Sök igen", lambda: scan(page, holder)), "quiet-action"))
            again.set_halign(Gtk.Align.START)
            scan(page, holder)
    holder.show_all()


def switched(page, holder, on):
    run_async(lambda: wifi.radio(on), lambda _ok: GLib.timeout_add(1500, lambda: again(page, holder)),
              lambda _e: None)
    return False


def again(page, holder):
    if not gone(holder):
        run_async(wifi.available, lambda state: shown(page, holder, state), lambda _e: shown(page, holder, None))
    return False


def searching(holder):
    clear(holder.list)
    add(holder.list, label("Söker efter nätverk …", "small")).set_xalign(0)
    holder.list.show_all()


def scan(page, holder, rescan="auto"):
    if gone(holder):
        return
    searching(holder)
    run_async(lambda: wifi.networks(rescan=rescan), lambda found: listed(page, holder, found), lambda _e: listed(page, holder, []))


def listed(page, holder, found):
    if gone(holder):
        return
    clear(holder.list)
    if not found:
        add(holder.list, label("Inga nätverk inom räckhåll.", "small")).set_xalign(0)
    for network in found:
        network_row(page, holder, network)
    holder.list.show_all()


def strength(signal):
    """▂▄▆█ with the bars the signal does not reach dimmed, as nmcli shows it."""
    reached = wifi.bars(signal)
    marks = "▂▄▆█"
    return marks[:reached] + f'<span alpha="30%">{marks[reached:]}</span>'


def network_row(page, holder, network):
    """One network: the whole row joins it. The strength first, in one column for every row, then
    the name; Ansluten or Lösenord at the end, and Glöm for a saved one under the pointer, as
    Återställ beside a changed setting."""
    row = add(holder.list, box(True, space=0, cls="setting"))
    line = add(row, box(space=10))
    join = add(line, mark(Gtk.Button(), "link-row"), True)
    inner = box(space=12)
    bars = add(inner, label("", "signal", raw=True))
    bars.set_markup(strength(network.signal))
    bars.set_tooltip_text(f"{network.signal} %")
    add(inner, label(network.ssid, limit=32, raw=True), True)
    if network.active:
        add(inner, label("Ansluten", "accent"))
    elif network.secure and not network.known:
        add(inner, label("Lösenord", "small"))
    join.add(inner)
    join.get_accessible().set_name(f"{network.ssid}, {network.signal} %")
    row.words = " ".join((network.ssid, "wi-fi wifi", T("Nätverk"))).casefold()
    row.status = add(row, label("", "small"))
    row.status.set_xalign(0)
    row.status.set_no_show_all(True)
    if network.known:
        forget = add(line, mark(button("Glöm", lambda: forgotten(page, holder, network, row)), "reset"))
        forget.get_accessible().set_name(T("Glöm") + " " + network.ssid)
    if network.secure and not network.known and not network.active:
        row.ask = add(row, Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN))
        asking = box(space=8)
        entry = add(asking, Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD), True)
        entry.set_placeholder_text(T("Lösenord"))
        entry.get_accessible().set_name(T("Lösenord för") + " " + network.ssid)
        go = add(asking, mark(button("Anslut", lambda: joined(page, holder, network, row, entry)), "primary"))
        entry.connect("activate", lambda _e: go.clicked())
        row.ask.add(asking)
        join.connect("clicked", lambda _b: reveal(row, entry))
    elif not network.active:
        join.connect("clicked", lambda _b: joined(page, holder, network, row))
    return row


def reveal(row, entry):
    row.ask.set_reveal_child(not row.ask.get_reveal_child())
    if row.ask.get_reveal_child():
        entry.grab_focus()


def say(row, text):
    row.status.set_text(T(text))
    row.status.show()


def joined(page, holder, network, row, entry=None):
    password = entry.get_text() if entry is not None else None
    if entry is not None:
        if not password:
            entry.grab_focus()
            return
        entry.set_text("")  # Not kept in the field: it now is NetworkManager's to keep.
    say(row, "Ansluter …")
    run_async(lambda: wifi.connect(network, password), lambda result: connected(page, holder, row, result),
              lambda _e: connected(page, holder, row, (False, "")))


def connected(page, holder, row, result):
    if gone(holder):
        return
    ok, said = result
    if ok:
        scan(page, holder, rescan="no")
        return
    say(row, "Det gick inte att ansluta. Kontrollera lösenordet och försök igen.")
    row.status.set_tooltip_text(said or None)  # nmcli's own words, in English, for whoever wants them.


def forgotten(page, holder, network, row):
    say(row, "Glömmer …")
    run_async(lambda: wifi.forget(network), lambda _r: scan(page, holder, rescan="no"),
              lambda _e: scan(page, holder, rescan="no"))
