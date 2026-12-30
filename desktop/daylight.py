"""Light by day, dark by night, and warmer screen colours in the evening. No GTK here.

Appearance "auto" switches KLART between light and dark at two clock times. The reading
light (wlsunset) lowers the colour temperature: "auto" from the dark time until the light
time, "on" all the time. Labwc's title bars and menus follow through a themerc-override
in ~/.config/labwc, which Labwc reads before the system one.
"""
from datetime import timedelta

import design
import palette
import lang
from lang import T

DAY_K = 6500  # wlsunset's neutral daylight.
EDGE = 120    # Minutes of dawn after it gets light, and of evening before it gets dark.
FADE = 1800   # Seconds the reading light takes to come and go.


def minutes(clock):
    hours, mins = clock.split(":")
    return int(hours) * 60 + int(mins)


def dark_at(now, light_from, dark_from):
    """Dark between dark_from and light_from, also across midnight. Equal times: never dark."""
    t, light, dark = now.hour * 60 + now.minute, minutes(light_from), minutes(dark_from)
    if light == dark:
        return False
    if dark > light:
        return not light <= t < dark
    return dark <= t < light


def wants_dark(prefs, now):
    if palette.dark_only():
        return True
    if prefs["appearance"] == "auto":
        return dark_at(now, prefs["light_from"], prefs["dark_from"])
    return prefs["appearance"] == "dark"


def after(now, minute):
    """The next time the clock shows this minute of the day."""
    later = now.replace(hour=minute // 60, minute=minute % 60, second=0, microsecond=0)
    return later if later > now else later + timedelta(days=1)


def next_change(now, light_from, dark_from):
    """The next moment the auto appearance flips, for the settings page."""
    light, dark = minutes(light_from), minutes(dark_from)
    if light == dark:
        return None
    return after(now, light if dark_at(now, light_from, dark_from) else dark)


def phase(now, light_from, dark_from):
    """The time of the day for the wallpaper packs. Night is exactly when it is dark, so windows
    and picture change together; the first and the last two hours of light are dawn and evening
    (a third each of a day shorter than six hours)."""
    if dark_at(now, light_from, dark_from):
        return "natt"
    length = (minutes(dark_from) - minutes(light_from)) % 1440 or 1440
    since = (now.hour * 60 + now.minute - minutes(light_from)) % 1440
    edge = min(EDGE, length // 3)
    return "gryning" if since < edge else "kvall" if since >= length - edge else "dag"


def next_phase(now, light_from, dark_from):
    """(when, phase): the next time the wallpaper changes."""
    light, dark = minutes(light_from), minutes(dark_from)
    length = (dark - light) % 1440 or 1440
    edge = min(EDGE, length // 3)
    times = sorted(after(now, minute % 1440) for minute in (light, light + edge, light + length - edge, dark))
    return next((later, phase(later, light_from, dark_from)) for later in times  # Even without a night, dawn
                if phase(later, light_from, dark_from) != phase(now, light_from, dark_from))  # follows evening.


def reading_light(prefs):
    """The wlsunset command for the reading light, or None when it is off.

    wlsunset needs a lower night than day temperature; "on" sets them one kelvin apart,
    which keeps the screen warm all day and night.
    """
    warm, kelvin = prefs["warm"], prefs["warm_k"]
    if warm == "off":
        return None
    if warm == "on":
        return ["wlsunset", "-t", str(kelvin), "-T", str(kelvin + 1), "-S", prefs["light_from"],
                "-s", prefs["dark_from"], "-d", "60"]
    return ["wlsunset", "-t", str(kelvin), "-T", str(DAY_K), "-S", prefs["light_from"],
            "-s", prefs["dark_from"], "-d", str(FADE)]


def labwc_theme(dark, tint=None):
    """Title bars and menus in KLART's colours. The light one is also the system file.

    KLART LUFT: the title bar is part of the window, not a coloured band. The window in use is
    told apart by its darker text and controls, monochrome and on the right.
    """
    c = palette.tinted(dark, tint)
    # KLART LUGNT: a soft edge, a little deeper than the lines, so a window still ends against a
    # light wallpaper without a dark frame around it.
    frame = palette.mix(c["line"], palette.FRAME, 0.35) if not dark else c["line"]
    return f"""# KLART: generated from desktop/palette.py ({'dark' if dark else 'light'}).
border.width: {design.BORDER}
window.active.shadow.size: 14
window.inactive.shadow.size: 8
window.active.shadow.color: #00000030
window.inactive.shadow.color: #0000001a
window.titlebar.padding.height: 7
window.active.border.color: {frame}
window.inactive.border.color: {c['line']}
window.active.title.bg.color: {c['tabs']}
window.inactive.title.bg.color: {c['panel']}
window.active.label.text.color: {c['ink']}
window.inactive.label.text.color: {c['dim']}
window.active.button.unpressed.image.color: {c['ink']}
window.inactive.button.unpressed.image.color: {c['dim']}
window.active.title.separator.color: {c['tabs']}
window.inactive.title.separator.color: {c['tabs']}
menu.border.color: {frame}
menu.items.bg.color: {c['paper']}
menu.items.text.color: {c['ink']}
menu.items.active.bg.color: {c['sel']}
menu.items.active.text.color: {c['ink']}
menu.items.padding.x: 14
menu.items.padding.y: 7
menu.separator.color: {c['line']}
osd.bg.color: {c['paper']}
osd.border.color: {frame}
osd.label.text.color: {c['ink']}
"""


def describe(prefs, now):
    """One line for the settings page: what happens next."""
    if prefs["appearance"] != "auto":
        return ""
    when = next_change(now, prefs["light_from"], prefs["dark_from"])
    if when is None:
        return T("Samma tid för ljust och mörkt: KLART är ljust hela dygnet.")
    to = T("ljust") if wants_dark(prefs, now) else T("mörkt")
    day = "" if when.date() == now.date() else " " + T("i morgon")
    return T("Blir {to} klockan {time}{day}.", to=to, time=lang.clock(when.hour, when.minute), day=day)


def describe_phase(prefs, now):
    """One line under the wallpaper packs: what the picture shows now and when it changes."""
    names = {"gryning": T("gryning"), "dag": T("dag"), "kvall": T("kväll"), "natt": T("natt")}
    when, to = next_phase(now, prefs["light_from"], prefs["dark_from"])
    return T("Nu {now}, {to} från {time}.", now=names[phase(now, prefs["light_from"], prefs["dark_from"])],
             to=names[to], time=lang.clock(when.hour, when.minute))
