"""The laptop's battery: a word when it is running out, and nothing on the screen until then.

A level that is always in view takes the eye from the work, as a clock does. KLART says so when it is
low, once, and again when it is nearly empty. Before it is quite empty the computer goes to sleep, so
that what was open is still there. Whoever wants to know in between finds it by the word batteri in
Sök, in Ström and in Datorns hälsa.

Read from /sys, so no service of its own is needed. No GTK here.
"""
from pathlib import Path

import lang
from lang import T

LOW, NEARLY, EMPTY = 15, 5, 3  # Percent.
CALM, ALERT = 60, 2  # Seconds between two looks: usually, and while a word about it is on the screen.
LINGER = 12  # Seconds the first word stays. The second stays until the charger is in.
NOTICE = 60  # Seconds from "the computer goes to sleep" until it does.


class Battery:
    """percent, whether the charger is in (mains), whether it charges, and the hours left or None."""

    def __init__(self, percent, mains, charging=False, hours=None):
        self.percent, self.mains, self.charging, self.hours = percent, mains, charging, hours


def word(folder, name):
    try:
        return (folder / name).read_text().strip()
    except (OSError, UnicodeDecodeError):
        return ""


def number(folder, *names):
    """The first of these files that holds a number. A rate is negative on some computers."""
    for name in names:
        try:
            return abs(int(word(folder, name)))
        except ValueError:
            continue
    return None


def read(sysfs=Path("/sys")):
    """All the computer's own batteries as one, or None without any. Not the mouse's."""
    now = full = rate = 0
    units, levels, states = set(), [], []
    for folder in sorted(sysfs.glob("class/power_supply/*")):
        if word(folder, "type") != "Battery" or word(folder, "scope") == "Device" or word(folder, "present") == "0":
            continue
        unit = "energy" if (folder / "energy_now").exists() else "charge"
        have, room = number(folder, unit + "_now"), number(folder, unit + "_full")
        level = number(folder, "capacity")
        if have is not None and room:
            units.add(unit)
            now, full = now + have, full + room
            rate += number(folder, "power_now" if unit == "energy" else "current_now") or 0
            levels.append(100 * have / room if level is None else level)
        elif level is not None:
            units.add("")
            levels.append(level)
        else:
            continue
        states.append(word(folder, "status"))
    if not levels:
        return None
    whole = len(units) == 1 and full  # Two batteries that count in different units have no sum.
    percent = 100 * now / full if whole and len(levels) > 1 else sum(levels) / len(levels)
    mains = "Discharging" not in states
    hours = now / rate if whole and rate and not mains else None
    return Battery(max(0, min(100, round(percent))), mains, "Charging" in states,
                   hours if hours is not None and hours < 48 else None)


def left(hours):
    """How long, no more exact than it is known: 25 minuter, en timme, 2,5 timmar."""
    if hours < 0.95:
        return T("{n} minuter", n=max(5, 5 * round(hours * 12)))
    halves = round(hours * 2) / 2
    if halves <= 1:
        return T("en timme")
    return T("{n} timmar", n=lang.point(f"{halves:g}"))


def line(battery):
    """In one line: 64 %, räcker ungefär 3 timmar."""
    if battery.charging:
        return T("{p} %, laddas", p=battery.percent)
    if battery.mains:
        return T("{p} %, laddaren är i", p=battery.percent)
    if battery.hours is None:
        return T("{p} % kvar", p=battery.percent)
    return T("{p} %, räcker ungefär {time}", p=battery.percent, time=left(battery.hours))


class Guard:
    """Looks at the battery and says each thing once until the charger has been in. show(heading,
    text, seconds) puts a word on the screen, 0 seconds until hide(). later(seconds, call) is a timer."""

    def __init__(self, look, show, hide, sleep, later):
        self.read, self.show, self.hide, self.sleep, self.later = look, show, hide, sleep, later
        self.told = 101  # The lowest level KLART has spoken about since the charger was in.
        later(ALERT, self.look)

    def look(self):
        battery = self.read()
        if battery is None or battery.mains:
            if self.told <= 100:
                self.told = 101
                self.hide()
        else:
            level = next((level for level in (EMPTY, NEARLY, LOW) if battery.percent <= level), 101)
            if level < self.told:
                self.told = level
                self.say(level, battery)
        self.later(CALM if self.told > 100 else ALERT, self.look)

    def say(self, level, battery):
        if level == EMPTY:
            self.show(T("Datorn somnar om en minut"),
                      T("Batteriet är slut. Det du har öppet finns kvar när du ansluter laddaren och väcker datorn."), 0)
            self.later(NOTICE, self.rest)
        elif level == NEARLY:
            self.show(T("Batteriet är nästan slut"),
                      T("{p} % kvar. Anslut laddaren. Vid {empty} % somnar datorn, så att det du har öppet finns kvar.",
                        p=battery.percent, empty=EMPTY), 0)
        else:
            self.show(T("Batteriet är snart slut"), T("{line}. Anslut laddaren.", line=line(battery)), LINGER)

    def rest(self):
        """Once each time it runs out: a worn battery that says 0 % for an hour is not a reason to put
        the computer to sleep again and again."""
        battery = self.read()
        if battery is not None and not battery.mains:
            self.hide()
            self.sleep()
