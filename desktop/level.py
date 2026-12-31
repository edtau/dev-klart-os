"""What the laptop's own keys have just changed: volume, microphone or the screen's light. Shown for a
moment (notice.Level) and gone again, so that the key's answer is seen and nothing stays. No GTK here.
"""
from pathlib import Path

import sound
from lang import T

NAMES = {"volume": "Volym", "mic": "Mikrofon", "light": "Ljusstyrka"}
OFF = {"volume": "Ljudet är av", "mic": "Mikrofonen är av"}


def light(sysfs=Path("/sys")):
    """The built-in screen's light in per cent, or None: a desktop computer's screen has its own keys."""
    for screen in sorted(sysfs.glob("class/backlight/*")):
        try:
            most = int((screen / "max_brightness").read_text())
            return max(0, min(100, round(100 * int((screen / "brightness").read_text()) / most)))
        except (OSError, ValueError, ZeroDivisionError):
            continue
    return None


def read(kind, sysfs=Path("/sys"), heard=sound.read):
    """(its name, per cent, the words beside the bar), or None when there is nothing to show."""
    if kind == "light":
        percent = light(sysfs)
        return None if percent is None else (T(NAMES[kind]), percent, f"{percent} %")
    if kind not in NAMES:
        return None
    found = heard(sound.SINK if kind == "volume" else sound.SOURCE)
    if found is None:
        return None
    percent, muted = found
    return (T(OFF[kind]), 0, "") if muted else (T(NAMES[kind]), percent, f"{percent} %")
