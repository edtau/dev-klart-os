"""KLART in Swedish or English. No GTK here.

The interface is written in Swedish; the Swedish text is the key. T() gives the English text
when the language is English, and the Swedish text otherwise or when no translation exists,
so a missing line is never blank. Texts with fields use str.format names: T("{n} objekt", n=3).
The English lines are in en.json next to this file.
"""
import json
from pathlib import Path

LANGUAGES = (("sv", "Svenska"), ("en", "English"))
HERE = Path(__file__).resolve().parent
_EN = {}
_state = {"lang": "sv"}


def load(path=None):
    """Read en.json once. A broken file leaves KLART in Swedish rather than stopping it."""
    try:
        data = json.loads((path or HERE / "en.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    _EN.clear()
    _EN.update({k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str) and v})


def use(code):
    _state["lang"] = code if code in dict(LANGUAGES) else "sv"
    if _state["lang"] == "en" and not _EN:
        load()


def current():
    return _state["lang"]


def decimal(value, digits=1):
    """A number as the interface language writes it: 4,1 in Swedish, 4.1 in English."""
    text = f"{value:.{digits}f}"
    return text.replace(".", ",") if _state["lang"] == "sv" else text


def clock(hour, minute):
    """A time of day as the interface language writes it: 07.00 in Swedish, 07:00 in English."""
    return f"{hour:02d}{'.' if _state['lang'] == 'sv' else ':'}{minute:02d}"


def gigabytes(gb):
    """Sizes the same way everywhere in KLART: 3,2 GB under ten, 91 GB above."""
    return f"{decimal(gb)} GB" if gb < 10 else f"{gb:.0f} GB"


def T(text, **fields):
    if not isinstance(text, str):
        return text
    out = _EN.get(text, text) if _state["lang"] == "en" else text
    if fields:
        try:
            return out.format(**fields)
        except (KeyError, IndexError, ValueError):
            return text.format(**fields)
    return out


def translated_menu(xml):
    """Labwc's menu.xml with every label in English: "Stäng · Alt + F4" becomes "Close · Alt + F4".
    Keys and names stay as they are."""
    import re
    if not _EN:
        load()

    def one(match):
        parts = [_EN.get(part, part) for part in match.group(1).split(" · ")]
        return 'label="' + " · ".join(parts) + '"'
    return re.sub(r'label="([^"]+)"', one, xml)


def follow_gettext(code):
    """GTK's own words in the language KLART speaks: LANGUAGE for this program, read again now.
    Called when a KLART window program starts and when the language changes while it runs."""
    import locale
    import os
    os.environ.update(session_environment(code))
    try:
        locale.setlocale(locale.LC_MESSAGES, "")  # Makes gettext read LANGUAGE again.
    except locale.Error:
        pass


def session_environment(code):
    """Language variables for programs KLART starts: gettext programs follow LANGUAGE, and dates
    and numbers keep the Swedish format of the installed locale."""
    return {"LANGUAGE": "en_GB:en"} if code == "en" else {"LANGUAGE": "sv_SE:sv"}
