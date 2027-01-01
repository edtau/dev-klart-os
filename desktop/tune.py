"""What the AI window and klart-ai do with songs in notes: a whole song from words (compose.py), or drums to one of
the person's own (drummer.py), written in Musik beside what else the AI has made. No GTK here.

Nothing is fetched for it. The language model the person has thinks the song out; without one KLART does.
"""
from dataclasses import dataclass, field
import os
from pathlib import Path
import re

import compose
import create
import drummer
from lang import T
import midi

# Made with no engine of its own, so it is not among the store's (create.KINDS).
MIDI = create.Kind("midi", "MIDI", "KLART OS", "Skriver en låt i noter, att ändra i ett musikprogram.", 2, .1, ())
WORD = re.compile(r"(?:,?\s*\b(?:som|i|till|as|in|for)\s+)?(?<![\w-])midi(?:[- ]?(?:låt\w*|fil\w*|spår\w*|format|songs?|files?|tracks?))?(?![\w-])", re.I)
LIMIT = 900  # Tokens: the form takes about 300.


@dataclass
class Made:
    path: Path
    about: str  # Pop · A-moll · 112 BPM · 2:41 · 6 spår
    alone: Path = None  # The drums for themselves.
    notes: list = field(default_factory=list)  # What the person ought to know about it.
    by: str = ""


def asks(text):
    """Whether the words ask for notes and not for sound."""
    return bool(WORD.search(text))


def without_word(text):
    return create.tidy(WORD.sub("", text))


def suffixed(path):
    return Path(path).suffix.lower() in midi.SUFFIXES


def thought(think, messages, form):
    """A model's answer as a form, or {} when there is no model or it says something else."""
    return compose.answer(think(messages, form)) if think else {}


def save(song, name, rights=0o644):
    """Written whole or not at all, under a name that is free."""
    shelf = create.shelf(create.MUSIC)
    shelf.mkdir(parents=True, exist_ok=True)
    path = create.free(shelf, name, ".mid")
    part = path.with_name(f".{path.name}.del")
    try:
        part.write_bytes(midi.pack(song))
        part.chmod(rights)
        part.rename(path)
    finally:
        part.unlink(missing_ok=True)
    return path


def chance(seed):
    return int.from_bytes(os.urandom(3), "big") if seed is None else seed


def write(text, think=None, by="", cancelled=lambda: False, seed=None):
    """A whole song from a description. think(messages, form) asks the language model. None when stopped."""
    about = create.song(without_word(text) or text)[0]
    seconds = create.span(about, compose.LONGEST) if create.SPAN.search(about) else None
    wanted = create.tidy(create.SPAN.sub("", about)) or about
    said = thought(think, compose.messages(wanted), compose.form())
    if cancelled():
        return None
    made = compose.plan(wanted, said, seconds, chance(seed), by if said else "")
    song = compose.compose(made)
    path = save(song, create.file_name(about))
    return Made(path, f"{made.said()} · {midi.facts(midi.parse(midi.pack(song)))}", notes=[] if said else [without(by)], by=made.by)


def drums(file, text="", think=None, by="", cancelled=lambda: False, seed=None):
    """Drums to the song in a file: a new file with all that was in it, and one with the drums alone."""
    song = midi.read(file)
    heard, text = drummer.listen(song), without_word(text)
    said = {}
    if text and not drummer.named(text):
        said = thought(think, drummer.messages(text, heard), drummer.form())
    if cancelled():
        return None
    whole, alone, way = drummer.add(song, text, said, heard, chance(seed), by if said else "")
    name = Path(file).stem[:80].strip() or T("Utan namn")
    path = save(whole, T("{name} med trummor", name=name))
    other = save(alone, T("{name} bara trummor", name=name))
    notes = []
    if heard.drums:
        notes.append(T("Låten hade trummor. De är utbytta i den nya filen, och din egen fil är orörd."))
    if heard.loose:
        notes.append(T("Låten är fritt spelad och följer inte filens taktstreck, så trummorna kan hamna fel."))
    return Made(path, f"{way} · {midi.facts(midi.parse(midi.pack(whole)))}", other, notes, by if said else "")


def without(by):
    return T("Språkmodellen gav inget svar som gick att spela, så KLART valde själv.") if by else \
        T("Gjord utan språkmodell. Med en modell under Skriva följer låten dina ord bättre.")
