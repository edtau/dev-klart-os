"""Standard MIDI files: read, kept as they are, and written so that other music programs take them.

A song is its tracks, each a list of (tick, the event's own bytes). What KLART does not understand in someone's
file goes along untouched. Always written as format 1, a track for each instrument: GarageBand does not take
all tracks in one, and FL Studio takes the name .mid and not .midi. No GTK here, and nothing but Python.
"""
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
import struct

from lang import T

DRUMS = 9  # Channel 10 as people count: General MIDI's drums.
LARGEST = 8_000_000  # Bytes. The longest songs are a few hundred thousand.
SUFFIXES = (".mid", ".midi", ".kar")


class Trouble(Exception):
    """What went wrong, in words for the person."""


@dataclass
class Song:
    division: int = 480  # Ticks to a quarter note.
    tracks: list = field(default_factory=list)


@dataclass(frozen=True)
class Note:
    track: int
    channel: int
    start: int
    end: int
    pitch: int
    velocity: int


@dataclass(frozen=True)
class Bar:
    start: int
    length: int
    beats: int
    unit: int

    @property
    def steps(self):
        """Sixteenths in the bar: 16 in 4/4, 12 in 3/4 and 6/8."""
        return max(1, self.beats * 16 // self.unit)


# ---------------------------------------------------------------------- reading
def number(data, at):
    """A length as MIDI writes it, seven bits at a time: (value, where the next thing begins)."""
    value = 0
    for _ in range(4):
        byte = data[at]
        at += 1
        value = value << 7 | byte & 0x7F
        if not byte & 0x80:
            return value, at
    raise ValueError("a length that does not end")


def events(data):
    """A track's events. A file that is cut short gives what there is of it."""
    out, at, tick, running = [], 0, 0, None
    try:
        while at < len(data):
            wait, at = number(data, at)
            tick += wait
            status = data[at]
            if status & 0x80:
                at += 1
            elif running is None:
                raise ValueError("data without an event")
            else:
                status = running
            if status == 0xFF:
                kind, begun = data[at], at
                size, at = number(data, at + 1)
                if at + size > len(data):
                    break
                if kind == 0x2F:
                    break
                out.append((tick, b"\xff" + data[begun:at + size]))
                at += size
            elif status in (0xF0, 0xF7):
                begun = at
                size, at = number(data, at)
                out.append((tick, bytes((status,)) + data[begun:at + size]))
                at += size
            elif status >= 0xF0:
                raise ValueError("not an event for a file")
            else:
                size = 1 if status >> 4 in (0xC, 0xD) else 2
                body = data[at:at + size]
                if len(body) < size:
                    break
                if max(body) > 127:
                    raise ValueError("not a MIDI value")
                out.append((tick, bytes((status,)) + body))
                at, running = at + size, status
    except IndexError:
        pass
    return out


def parse(data):
    if data[:4] == b"RIFF" and data[8:12] == b"RMID":  # A MIDI file in Windows' wrapping.
        data = data[20:]
    try:
        if data[:4] != b"MThd":
            raise ValueError("no header")
        size, form, _count, division = struct.unpack(">IHHh", data[4:14])
        if form > 2 or division <= 0:
            raise ValueError("film time or an unknown format")
        tracks, at = [], 8 + size
        while at + 8 <= len(data):
            name, size = data[at:at + 4], int.from_bytes(data[at + 4:at + 8], "big")
            if name == b"MTrk":
                tracks.append(events(data[at + 8:at + 8 + size]))
            at += 8 + size
    except (ValueError, struct.error) as err:
        raise Trouble(T("Filen går inte att läsa som MIDI.")) from err
    song = Song(division, tracks)
    if form == 0 or len(tracks) == 1:
        song = apart(song)
    if not notes(song):
        raise Trouble(T("Filen har inga toner."))
    return song


def read(path):
    try:
        if Path(path).stat().st_size > LARGEST:
            raise Trouble(T("Filen är för stor för att vara en MIDI-låt."))
        return parse(Path(path).read_bytes())
    except OSError as err:
        raise Trouble(T("Filen går inte att läsa: {err}", err=err.strerror or err)) from err


def apart(song):
    """Everything in one track becomes a track for each channel, and one first for tempo and time."""
    whole = [event for track in song.tracks for event in track]
    channels = sorted({body[0] & 15 for _tick, body in whole if body[0] < 0xF0})
    out = [[(tick, body) for tick, body in whole if body[0] >= 0xF0]]
    return Song(song.division, out + [[(tick, body) for tick, body in whole if body[0] < 0xF0 and body[0] & 15 == channel]
                                      for channel in channels])


def notes(song):
    """Every note, in the order they begin."""
    out = []
    for index, track in enumerate(song.tracks):
        open_, last = {}, 0
        for tick, body in track:
            last = tick
            kind = body[0] >> 4
            if kind not in (8, 9):
                continue
            key = body[0] & 15, body[1]
            if kind == 9 and body[2]:
                open_.setdefault(key, []).append((tick, body[2]))
            elif open_.get(key):
                begun, velocity = open_[key].pop(0)
                out.append(Note(index, key[0], begun, max(tick, begun + 1), key[1], velocity))
        for (channel, pitch), left in open_.items():  # Never let go of: to the track's end.
            out += [Note(index, channel, begun, max(last, begun + 1), pitch, velocity) for begun, velocity in left]
    return sorted(out, key=lambda note: (note.start, note.pitch))


def meta(song, kind):
    """(tick, bytes) of one kind of fact in all tracks: 0x51 is tempo, 0x58 the time signature."""
    found = []
    for track in song.tracks:
        for tick, body in track:
            if body[0] == 0xFF and body[1] == kind:
                size, at = number(body, 2)
                found.append((tick, body[at:at + size]))
    return sorted(found, key=lambda item: item[0])


def tempos(song):
    """[(tick, microseconds to a quarter note), ...], from the song's beginning."""
    found = [(tick, int.from_bytes(body, "big")) for tick, body in meta(song, 0x51) if len(body) == 3 and any(body)]
    return found if found and found[0][0] == 0 else [(0, 500_000), *found]


def bars(song, until=None):
    """The bars up to a tick, or to the last note. A new time signature begins a new bar."""
    until = max((note.end for note in notes(song)), default=0) if until is None else until
    signs = [(tick, body[0], 2 ** body[1]) for tick, body in meta(song, 0x58) if len(body) >= 2 and body[0] and body[1] < 7]
    if not signs or signs[0][0]:
        signs.insert(0, (0, 4, 4))
    out, at = [], 0
    while at < until:
        _tick, beats, unit = [sign for sign in signs if sign[0] <= at][-1]
        length = max(1, song.division * 4 * beats // unit)
        ahead = [tick for tick, *_ in signs if at < tick < at + length]
        if ahead:
            length = ahead[0] - at  # An upbeat, written as a short bar of its own.
        out.append(Bar(at, length, beats, unit))
        at += length
    return out


def seconds(song, tick=None):
    """How long it plays, to a tick or to the last note."""
    tick = max((note.end for note in notes(song)), default=0) if tick is None else tick
    changes, total = tempos(song), 0
    for index, (begun, tempo) in enumerate(changes):
        ends = min(tick, changes[index + 1][0]) if index + 1 < len(changes) else tick
        total += max(0, ends - begun) * tempo
    return total / song.division / 1_000_000


def bpm(song):
    """The tempo it has for the longest time."""
    changes, until = tempos(song), max((note.end for note in notes(song)), default=0)
    spent = {}
    for index, (begun, tempo) in enumerate(changes):
        ends = changes[index + 1][0] if index + 1 < len(changes) else max(until, begun + 1)
        spent[tempo] = spent.get(tempo, 0) + max(0, min(ends, max(until, 1)) - begun)
    return round(60_000_000 / max(spent, key=spent.get))


# ---------------------------------------------------------------------- writing
def length(value):
    out = bytes((value & 0x7F,))
    while value := value >> 7:
        out = bytes((value & 0x7F | 0x80,)) + out
    return out


def said(kind, text):
    """A fact in words: 1 a comment, 3 the track's name, 6 a marker."""
    body = text.encode("utf-8") if isinstance(text, str) else text
    return bytes((0xFF, kind)) + length(len(body)) + body


def rank(body):
    """What goes first when several things happen at once: facts, settings, notes that end, notes that begin."""
    kind = body[0] >> 4
    return 0 if kind == 0xF else 3 if kind == 9 and body[2] else 2 if kind in (8, 9) else 1


def pack(song):
    """The file's bytes."""
    out = b"MThd" + struct.pack(">IHHH", 6, 1, len(song.tracks), song.division)
    for track in song.tracks:
        body, before = bytearray(), 0
        for tick, event in sorted(track, key=lambda item: item[0]):
            body += length(tick - before) + event
            before = tick
        body += b"\0\xff\x2f\0"
        out += b"MTrk" + struct.pack(">I", len(body)) + bytes(body)
    return out


def head(tempo, beats, unit, name, comment, markers=(), key=None, division=480):
    """The first track: what goes for the whole song. key is (sharps or, below zero, flats, whether it is minor)."""
    click = 36 if unit == 8 and beats % 3 == 0 else 96 // unit
    track = [(0, said(3, name)), (0, said(1, comment)),
             (0, said(0x51, round(60_000_000 / tempo).to_bytes(3, "big"))),
             (0, said(0x58, bytes((beats, unit.bit_length() - 1, click, 8))))]
    if key:
        track.append((0, said(0x59, struct.pack(">bB", key[0], int(key[1])))))
    return track + [(int(tick), said(6, text)) for tick, text in markers]


def part(name, channel, played, program=None, volume=100, pan=64):
    """A track. played is [(start, end, pitch, velocity), ...] in ticks. A tone that is struck again while it
    sounds ends first: many instruments would otherwise let it hang."""
    track = [(0, said(3, name))]
    if program is not None:
        track.append((0, bytes((0xC0 | channel, program))))
    track += [(0, bytes((0xB0 | channel, 7, volume))), (0, bytes((0xB0 | channel, 10, pan)))]
    ends, out = {}, []
    for start, end, pitch, velocity in sorted(played):
        start, end = round(start), round(end)
        if pitch in ends and ends[pitch][1] > start:
            ends[pitch][1] = start
        item = [start, max(end, start + 1), pitch, velocity]
        ends[pitch] = item
        out.append(item)
    for start, end, pitch, velocity in out:
        if end > start:
            track += [(start, bytes((0x90 | channel, pitch, max(1, min(127, round(velocity)))))),
                      (end, bytes((0x80 | channel, pitch, 64)))]
    return sorted(track, key=lambda item: (item[0], rank(item[1])))


def without_drums(song):
    """The song without notes on the drums' channel, and without tracks that were nothing else."""
    out = []
    for track in song.tracks:
        kept = [(tick, body) for tick, body in track if not (body[0] >> 4 in (8, 9, 0xA) and body[0] & 15 == DRUMS)]
        struck = any(body[0] >> 4 == 9 for _tick, body in track)
        if not struck or len(kept) == len(track) or any(body[0] >> 4 == 9 for _tick, body in kept):
            out.append(kept)
        else:  # Only drums: what it says of tempo and time stays.
            facts = [(tick, body) for tick, body in kept if body[0] == 0xFF and body[1] in (0x51, 0x58, 0x59)]
            if facts:
                out.append(facts)
    return Song(song.division, out)


def clock(seconds_):
    """2:41, as a player writes it."""
    return f"{int(seconds_ + .5) // 60}:{int(seconds_ + .5) % 60:02}"


def step_ticks(division):
    """A sixteenth in ticks, exactly."""
    return Fraction(division, 4)


def facts(song):
    """One line about a song: 112 BPM · 2:41 · 5 spår."""
    played = len({(note.track, note.channel) for note in notes(song)})
    return " · ".join((f"{bpm(song)} BPM", clock(seconds(song)), T("{n} spår", n=played)))
