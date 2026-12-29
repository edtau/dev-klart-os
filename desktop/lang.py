"""KLART in Swedish, English or any language that has a file here. No GTK here.

The interface is written in Swedish; the Swedish text is the key. Every other language is one file
next to this one, named by its code (en.json, de.json): the Swedish texts as keys, the language's
own as values, and a few lines about the language itself under keys that start with "#":

    "#namn":    the language's name in itself, as the language list shows it (English, Deutsch)
    "#locale":  the system locale the installer sets (en_US.UTF-8)
    "#gettext": LANGUAGE for programs KLART starts (en_GB:en)
    "#decimal": the decimal sign (".")
    "#klocka":  between hours and minutes (":")

Adding a language is adding such a file (docs/SPRAK.md); the language list, the installer,
Labwc's menu and the language test find it themselves. T() gives the language's text, else the
English, else the Swedish key, so a missing line is never blank. Texts with fields use str.format
names: T("{n} objekt", n=3).
"""
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SWEDISH = {"#namn": "Svenska", "#locale": "sv_SE.UTF-8", "#gettext": "sv_SE:sv", "#decimal": ",", "#klocka": "."}
NEEDED = ("#namn", "#locale", "#gettext", "#decimal", "#klocka")
FILE = re.compile(r"^[a-z]{2,3}\.json$")
_TEXT = {}  # Code: {Swedish text: the language's text}, read when first used.
_META = {"sv": SWEDISH}
_state = {"lang": "sv"}


def read(path):
    """(header, texts) of one language file. A broken or partial file gives what it can."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, {}
    if not isinstance(data, dict):
        return {}, {}
    pairs = [(k, v) for k, v in data.items() if isinstance(k, str) and isinstance(v, str) and v]
    return ({k: v for k, v in pairs if k.startswith("#")}, {k: v for k, v in pairs if not k.startswith("#")})


def available(folder=HERE):
    """(code, name) for Swedish first, then every language file in folder with a complete header,
    by name. A file without a name or locale is not a language yet: it is left out."""
    found = []
    for path in sorted(Path(folder).glob("*.json")):
        if not FILE.match(path.name) or path.stem == "sv":
            continue
        header, texts = read(path)
        if all(header.get(key) for key in NEEDED):
            _META[path.stem] = header
            if folder == HERE:
                _TEXT.setdefault(path.stem, texts)
            found.append((path.stem, header["#namn"]))
    return (("sv", SWEDISH["#namn"]), *sorted(found, key=lambda item: item[1].casefold()))


LANGUAGES = available()
CODES = tuple(code for code, _name in LANGUAGES)


def load(path=None, code="en"):
    """Read a language's file again (or another file for it). A broken file leaves its texts empty,
    so KLART shows the English or the Swedish rather than stopping."""
    header, texts = read(path or HERE / f"{code}.json")
    _TEXT[code] = texts
    if all(header.get(key) for key in NEEDED):
        _META[code] = header


def texts(code):
    if code not in _TEXT and code != "sv":
        load(code=code)
    return _TEXT.get(code, {})


def use(code):
    _state["lang"] = code if code in _META else "sv"


def current():
    return _state["lang"]


def info(code=None):
    """The language's header: its name, locale, gettext list, decimal sign and clock sign."""
    return _META.get(code or _state["lang"], _META.get("en", SWEDISH) if code != "sv" else SWEDISH)


def decimal(value, digits=1):
    """A number as the interface language writes it: 4,1 in Swedish, 4.1 in English."""
    return point(f"{value:.{digits}f}")


def point(text):
    """A number written with a point, with the language's own decimal sign: "4.1" becomes "4,1"."""
    return text.replace(".", info()["#decimal"])


def clock(hour, minute):
    """A time of day as the interface language writes it: 07.00 in Swedish, 07:00 in English."""
    return f"{hour:02d}{info()['#klocka']}{minute:02d}"


def gigabytes(gb):
    """Sizes the same way everywhere in KLART: 3,2 GB under ten, 91 GB above."""
    return f"{decimal(gb)} GB" if gb < 10 else f"{gb:.0f} GB"


def T(text, **fields):
    if not isinstance(text, str):
        return text
    code = _state["lang"]
    out = text if code == "sv" else texts(code).get(text) or texts("en").get(text, text)
    if fields:
        try:
            return out.format(**fields)
        except (KeyError, IndexError, ValueError):
            return text.format(**fields)
    return out


def pick(sv, en):
    """A text KLART keeps in both Swedish and English side by side (the store's descriptions):
    Swedish in Swedish, English in English, and in any other language its own line for the
    Swedish text when the file has one, else the English."""
    code = _state["lang"]
    if code == "sv":
        return sv
    if code == "en":
        return en
    return texts(code).get(sv) or en


def translated_menu(xml, code="en"):
    """Labwc's menu.xml with every label in a language: "Stäng · Alt + F4" becomes "Close · Alt + F4".
    Keys and names stay as they are."""
    saved = _state["lang"]
    _state["lang"] = code
    try:
        return re.sub(r'label="([^"]+)"',
                      lambda m: 'label="' + " · ".join(T(part) for part in m.group(1).split(" · ")) + '"', xml)
    finally:
        _state["lang"] = saved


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
    and numbers keep the format of the installed locale."""
    return {"LANGUAGE": info(code if code in _META else "sv")["#gettext"]}


if __name__ == "__main__":
    # klart-session, a shell script: the session's LANGUAGE for the language in preferences.json.
    import sys
    try:
        chosen = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")).get("language", "sv")
    except (IndexError, OSError, ValueError, AttributeError):
        chosen = "sv"
    print(chosen if chosen in CODES else "sv", session_environment(chosen)["LANGUAGE"])
