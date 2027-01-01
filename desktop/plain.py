"""Klarspråk: the computer described in whole sentences, where some of the words can be changed.

"Ljudet kommer ur högtalarna, ganska lågt." Go to högtalarna, type hörlurarna, and the sound moves there.
No GTK here; plainpage.py draws it. The sentences say how things are now, never what a setting is called.
What cannot be said in an ordinary sentence is not here: it is among the other sections.

A sentence has its words in braces: T("Skärmen är {look}."). Each word has a few choices, and each choice
reads well in the sentence, in Swedish and in English. Every word is written out as a whole phrase for
the translation, never put together from parts.
"""
import re
import subprocess

import lang
import palette
import sound
from lang import T

PART = re.compile(r"\{(\w+)\}")


class Word:
    """A word in a sentence that can be another. choices: [(value, what it says)], the one in use among them."""

    def __init__(self, key, value, choices, change, called=""):
        self.key, self.value, self.choices, self.change = key, value, choices, change
        self.called = called or key  # What a screen reader says the word is about.

    @property
    def text(self):
        return next((text for value, text in self.choices if value == self.value), "")

    def matching(self, typed):
        """The choices for what has been typed: those that begin so first, then those with a word that does."""
        from search import fold
        typed = " ".join(fold(typed).split())
        if not typed:
            return list(self.choices)
        said = [(f" {' '.join(fold(text).split())} ", choice) for choice in self.choices for text in [choice[1]]]
        first = [choice for text, choice in said if text.startswith(" " + typed)]
        return first + [choice for text, choice in said if " " + typed in text and choice not in first]


def sentence(text, **words):
    """The template as [text, Word, text, …]."""
    out, at = [], 0
    for found in PART.finditer(text):
        out += [text[at:found.start()], words[found[1]]]
        at = found.end()
    return [part for part in [*out, text[at:]] if part]


def nearest(value, choices):
    """The choice nearest a number: the volume is rarely exactly what a word stands for."""
    return min((choice for choice, _text in choices), key=lambda one: abs(one - value))


# ------------------------------------------------------------------ what KLART itself remembers
def screen(P, change):
    def word(key, called, *choices):
        choices = [(value, T(text)) for value, text in choices]
        value = P[key] if any(P[key] == one for one, _text in choices) else choices[0][0]
        return Word(key, value, choices, lambda new: change(**{key: new}), T(called))

    def theme():
        named = [(key, T(one["name"])) for key, one in palette.THEMES.items()]
        return Word("theme", P["theme"], [("", T("KLART:s eget"))] + named, lambda new: change(theme=new), T("Färgtema"))
    yield sentence(T("Skärmen är {look}. Färgerna är {warm}."),
                   look=word("appearance", "Ljust och mörkt", ("auto", "ljus om dagen och mörk om natten"),
                             ("light", "alltid ljus"), ("dark", "alltid mörk")),
                   warm=word("warm", "Varmare färger", ("auto", "varmare på kvällen"), ("on", "alltid varma"), ("off", "som vanligt")))
    yield sentence(T("Texten är {size}. Färgtemat är {theme}."),
                   size=word("scale", "Skala", (0, "lagom stor"), (100, "liten"), (125, "lite större"), (150, "större"),
                             (175, "ännu större"), (200, "stor"), (250, "mycket stor"), (300, "så stor den går")),
                   theme=theme())


def windows(P, change):
    """Only where windows can be moved (compositor.py)."""
    import compositor
    if compositor.there():
        yield sentence(T("Fönstren {aside}."), aside=Word(
            "aside", P["aside"], [(False, T("ligger där du lägger dem")), (True, T("kliver åt sidan för det du gör"))],
            lambda new: change(aside=new), T("Fönster")))


def rest(P, change):
    choices = [(5, T("efter fem minuter")), (10, T("efter tio minuter")), (30, T("efter en halvtimme")), (0, T("aldrig"))]
    yield sentence(T("Lämnar du datorn släcks och låses den {rest}."),
                   rest=Word("rest", P["rest"], choices, lambda new: change(rest=new), T("Släck och lås")))


def speech(P, change):
    names = {"sv": "svenska", "en": "engelska"}
    choices = [(code, T(names[code]) if code in names else name.casefold()) for code, name in lang.LANGUAGES]
    yield sentence(T("KLART talar {language}."),
                   language=Word("language", P["language"], choices, lambda new: change(language=new), T("Språk")))


# ------------------------------------------------------------------ what the computer has to be asked
VOLUMES = ((0, "helt tyst"), (15, "mycket lågt"), (30, "ganska lågt"), (50, "lagom högt"), (75, "högt"), (100, "så högt det går"))
# What PipeWire calls an output, and what a person does. The first that fits.
OUTPUTS = ((r"headphone|headset|hörlur", "hörlurarna"), (r"hdmi|displayport|\bdp\b", "skärmen"),
           (r"analog|speaker|built-in|inbyggt|högtalare", "högtalarna"), (r"digital|spdif|iec958", "den digitala utgången"))


def _run(command, run=subprocess.run, timeout=5):
    try:
        done = run(command, capture_output=True, text=True, timeout=timeout)
        return done.stdout if done.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def parse_sinks(text):
    """wpctl status → [(id, name, whether it is in use)] for the outputs."""
    found, inside = [], False
    for line in text.splitlines():
        bare = line.strip(" │├└─\t")
        if bare.endswith(":"):
            inside = bare == "Sinks:"
            continue
        row = re.match(r"(\*?)\s*(\d+)\.\s+(.+?)\s*(?:\[vol:.*)?$", bare) if inside else None
        if row:
            found.append((int(row[2]), row[3], bool(row[1])))
    return found


def outputs(sinks):
    """[(id, what it is called in a sentence)]. Two of a kind keep their own names."""
    said = []
    for number, name, _used in sinks:
        plain = next((words for sign, words in OUTPUTS if re.search(sign, name, re.IGNORECASE)), None)
        said.append((number, T(plain) if plain else name, name))
    words = [text for _n, text, _name in said]
    return [(number, name if words.count(text) > 1 else text) for number, text, name in said]


def parse_printers(listed, default):
    """lpstat -e and lpstat -d → ([names], the one in use or "")."""
    names = [line.strip() for line in listed.splitlines() if line.strip()]
    used = default.rpartition(":")[2].strip()
    return names, used if used in names else ""


def gather(run=subprocess.run):
    """Everything that is not in KLART's own settings. Run in a worker: a printer may be slow to answer."""
    import wifi
    state = wifi.available(run)
    connected = [wifi.fields(line) for line in _run(["nmcli", "-t", "-f", "TYPE,STATE", "device"], run).splitlines()]
    return {
        "sinks": parse_sinks(_run(["wpctl", "status"], run)), "volume": sound.read(sound.SINK, run),
        "mic": sound.read(sound.SOURCE, run), "wifi": state,
        "networks": wifi.networks(run, "no") if state == "wifi" else [],
        "cable": any(parts[:1] == ["ethernet"] and parts[1:2] == ["connected"] for parts in connected),
        "printers": parse_printers(_run(["lpstat", "-e"], run), _run(["lpstat", "-d"], run)),
        "updates": bool(_run(["systemctl", "is-enabled", "klart-update.timer"], run).strip() == "enabled"),
    }


def heard(facts, run=subprocess.run):
    if facts["volume"] is None:
        return
    percent, muted = facts["volume"]
    level = 0 if muted else max(nearest(percent, VOLUMES), 15 if percent else 0)

    def loud(new):
        return sound.set_mute(sound.SINK, new == 0, run) and (new == 0 or sound.set_volume(sound.SINK, new, run))
    volume = Word("volume", level, [(value, T(text)) for value, text in VOLUMES], loud, T("Volym"))
    places = outputs(facts["sinks"])
    if places:
        used = next((number for number, _name, in_use in facts["sinks"] if in_use), places[0][0])
        yield sentence(T("Ljudet kommer ur {place}, {volume}."), volume=volume,
                       place=Word("sink", used, places, lambda new: bool(_run(["wpctl", "set-default", str(new)], run) or True),
                                  T("Ljud")))
    else:
        yield sentence(T("Ljudet är {volume}."), volume=volume)
    if facts["mic"] is not None:
        yield sentence(T("Mikrofonen är {mic}."), mic=Word(
            "mic", not facts["mic"][1], [(True, T("på")), (False, T("av"))],
            lambda new: sound.set_mute(sound.SOURCE, not new, run), T("Mikrofon")))


def online(facts, run=subprocess.run):
    """Only networks it can join by itself: a new one's password is asked for under Nätverk."""
    import wifi
    joined = [one for one in facts["networks"] if one.active]
    if facts["cable"] and not joined:
        yield sentence(T("Datorn är med på nätet genom kabeln."))
    elif facts["wifi"] in ("wifi", "off"):
        ready = [one for one in facts["networks"] if one.active or one.known or not one.secure]
        by_name = {one.ssid: one for one in ready}

        def join(ssid):
            if not ssid:
                return wifi.radio(False, run)
            if facts["wifi"] == "off":
                return wifi.radio(True, run)
            return wifi.connect(by_name[ssid], run=run)[0]
        choices = [(ssid, T("med på {network}", network=ssid)) for ssid in by_name] or ([(True, T("med på ett nät den känner"))] if facts["wifi"] == "off" else [])
        yield sentence(T("Datorn är {network}."), network=Word(
            "network", joined[0].ssid if joined else "", choices + [("", T("inte med på något nät"))], join, T("Nätverk")))
    names, used = facts["printers"]
    if names:
        yield sentence(T("Den skriver ut på {printer}."), printer=Word(
            "printer", used, ([] if used else [("", T("ingen skrivare än"))]) + [(name, name.replace("_", " ")) for name in names],
            lambda new: subprocess.run(["lpoptions", "-d", new], capture_output=True).returncode == 0, T("Skrivare")))


def kept(facts):
    yield sentence(T("KLART uppdaterar sig självt, när något nytt finns.") if facts["updates"]
                   else T("KLART uppdaterar sig när du ber om det."))


def paragraphs(P, change, facts=None, run=subprocess.run):
    """The whole page: [[sentence, …], …]. Without facts only what KLART itself remembers, at once."""
    page = [[*screen(P, change), *windows(P, change)]]
    if facts:
        page += [list(heard(facts, run)), list(online(facts, run))]
        page.append([*rest(P, change), *kept(facts)])
    else:
        page.append(list(rest(P, change)))
    return [one for one in [*page, list(speech(P, change))] if one]


def said(parts):
    """A sentence as text, to read aloud."""
    return "".join(part if isinstance(part, str) else part.text for part in parts)
