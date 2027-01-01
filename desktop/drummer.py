"""Drums to a song the person already has: a .mid is listened through, and a drummer is added.

KLART hears where the bars are, how full each part is, whether the eighths swing and where the bass strikes, and
plays after that (groove.py). Words can say how: "jazzigt", "lugna vispar", "hårdare". The person's own file is never
changed: what comes out is a new one with everything that was in it, and one with the drums alone to put in a song
that is already open in another program. No GTK here.
"""
from dataclasses import dataclass
import random
import re
import statistics

import compose
import groove
from groove import fall
from lang import T
import midi

SOFTER = r"lugn\w*|försiktig\w*|mjuk\w*|enk(?:el|la|elt)|svag\w*|diskret\w*|visp\w*|soft\w*|gentle|quiet|simple|brush\w*"
HARDER = r"hård\w*|tung\w*|kraftig\w*|tuff\w*|röj\w*|mycket|full\w*|heavy|hard\w*|loud|powerful"
# The ways of playing a model may choose among, said so that it knows what they are.
WAYS = {"pop": "pop", "rock": "rock", "punk": "fast punk", "metal": "metal with double bass drum", "ballad": "slow and soft ballad", "house": "house, techno, dance",
        "synt": "eighties synth pop", "hiphop": "hip hop, lo-fi, trap", "funk": "funk, soul", "disco": "disco", "jazz": "jazz, swing with ride cymbal",
        "blues": "blues shuffle", "reggae": "reggae one drop", "country": "country train beat", "latin": "bossa nova, samba", "dans": "simple dance band beat",
        "film": "big film drums", "chip": "old video game"}


@dataclass
class Heard:
    """What a song is, as a drummer needs to know it."""
    bars: list
    levels: list  # For each bar: 0 silent, 1 little, 2 usual, 3 full.
    strikes: list  # For each bar: the steps where the bass strikes.
    bpm: int
    swung: bool
    loose: bool  # Played freely: its bar lines are not where the music is.
    drums: bool  # It had drums already.
    sounds: set  # General MIDI's numbers for its instruments.
    pace: float = 1  # Strokes to a beat.

    @property
    def steps(self):
        return statistics.mode(bar.steps for bar in self.bars)


def listen(song):
    """The song, heard from beginning to end."""
    every = midi.notes(song)
    notes = [note for note in every if note.channel != midi.DRUMS]
    if not notes:
        raise midi.Trouble(T("Filen har bara trummor. Det behövs toner att spela till."))
    quarter, bars = song.division, midi.bars(song, max(note.end for note in notes))
    within = [[] for _ in bars]
    at = 0
    for note in notes:
        while at + 1 < len(bars) and note.start >= bars[at + 1].start:
            at += 1
        within[at].append(note)
    places = [(note.start - bar.start) / quarter % 1 for bar, inside in zip(bars, within) for note in inside]

    def close(place, *grid):
        return any(min(abs(place - point), 1 - abs(place - point)) < .045 for point in grid)
    straight, late = sum(close(place, .5) for place in places), sum(close(place, 2 / 3) for place in places)
    astray = sum(not close(place, 0, .25, .5, .75, 1 / 3, 2 / 3) for place in places) / len(places)
    return Heard(bars, levels(bars, within), strikes(bars, within, quarter), midi.bpm(song), late >= 6 and late > 1.5 * straight, astray > .33,
                 len(every) > len(notes), {body[1] for track in song.tracks for _tick, body in track if body[0] >> 4 == 0xC and body[0] & 15 != midi.DRUMS},
                 len({note.start for note in notes}) * quarter / sum(bar.length for bar, inside in zip(bars, within) if inside))


def strikes(bars, within, quarter):
    """Where the bass strikes in each bar. The bass is the track that lies lowest, if any is low enough."""
    lines = {}
    for inside in within:
        for note in inside:
            lines.setdefault((note.track, note.channel), []).append(note.pitch)
    low = min(lines, key=lambda line: statistics.fmean(lines[line]))
    if statistics.fmean(lines[low]) > 54:
        return [()] * len(bars)
    out = []
    for bar, inside in zip(bars, within):
        steps = sorted({round((note.start - bar.start) * 4 / quarter) for note in inside if (note.track, note.channel) == low})
        out.append(tuple(step for step in steps if step < bar.steps) if 1 < len(steps) <= 6 else ())
    return out


def levels(bars, within):
    """How much there is to play to, four bars at a time: a drummer does not change with every bar."""
    most = max(len({note.start for note in inside}) for inside in within) or 1
    lines = max(len({(note.track, note.channel) for note in inside}) for inside in within) or 1
    sounding = [{(note.track, note.channel) for note in inside} for inside in within]
    felt = [.45 * len({note.start for note in inside}) / most + .35 * len(playing) / lines + .2 * statistics.fmean(note.velocity for note in inside) / 127
            if inside else 0 for inside, playing in zip(within, sounding)]
    first = next(index for index, inside in enumerate(within) if inside)
    blocks = [range(begin, min(begin + 4, len(bars))) for begin in range(first, len(bars), 4)]
    means = [statistics.fmean([felt[index] for index in block if felt[index]] or [0]) for block in blocks]
    usual = statistics.median([mean for mean in means if mean])
    rest = [mean for mean in means if mean >= usual * .72]  # An intro with one instrument is no measure of the others.
    low, wide = min(rest), max(rest) - min(rest)
    out = [0] * len(bars)
    for number, (block, mean) in enumerate(zip(blocks, means)):
        if mean < usual * .72:
            level = 1
        elif wide < .05:  # The same all through: then the drums are what makes it grow.
            level = 2 if number % 4 < 2 else 3
        else:
            level = 3 if mean > low + wide * .55 else 2
        for index in block:
            full = bars[index].length >= max(bar.length for bar in bars[index:index + 2])  # Not in an upbeat.
            out[index] = level if within[index] and full else 0
    return out


def guess(heard):
    """A way of playing from the song itself, when no one has said one."""
    if heard.swung:
        return "jazz" if heard.bpm >= 116 or 32 in heard.sounds else "blues"
    if heard.sounds & {29, 30}:
        return "rock"
    if heard.sounds & {38, 39}:
        return "synt"
    return "ballad" if heard.bpm < 82 and heard.pace < 2.8 else "pop" if heard.bpm < 138 else "rock"


def form():
    return {"type": "object", "properties": {"beat": {"type": "string", "enum": list(WAYS)}, "power": {"type": "integer", "minimum": 1, "maximum": 3}}, "required": ["beat", "power"]}


def messages(text, heard):
    """What the model is asked, when the words name no way of playing that KLART knows itself."""
    kinds = "\n".join(f"- {name}: {about}" for name, about in WAYS.items())
    return [{"role": "system", "content": "You choose how a drummer plays to a song. Answer with the JSON form only.\nbeat is one of:\n" + kinds
             + "\npower is 1 for soft, 2 for usual and 3 for hard."},
            {"role": "user", "content": f"The song: {heard.bpm} BPM{', swung' if heard.swung else ''}. The drums should be: {text.strip()[:300]}"}]


def chosen(text, heard, said=None):
    """(the beat, how hard: -1 to 1), from the person's words, then the model's, then the song."""
    style, said = compose.named(text), said or {}
    beat = compose.STYLES[style].beat if style and not (style == "ballad" and not re.search("ballad", text, re.I)) else ""
    power = -1 if compose.has(SOFTER, text) else 1 if compose.has(HARDER, text) else 0
    if not beat and said.get("beat") in WAYS:
        beat = said["beat"]
        power = power or {1: -1, 3: 1}.get(said.get("power"), 0)
    return beat or guess(heard), power


def named(text):
    """Whether the words say themselves how it should be played, so that no model is needed."""
    return bool(compose.named(text) or compose.has(SOFTER, text) or compose.has(HARDER, text))


def play(song, heard, beat, power=0, seed=0):
    """The drums: [(start, end, drum, velocity), ...] in the song's own ticks."""
    rng, quarter, out = random.Random(seed), song.division, []
    feel = "triol" if heard.swung else "rak" if groove.feel(beat) == "triol" else groove.feel(beat)
    shown = [max(1, min(3, level + power)) if level else 0 for level in heard.levels]
    if power < 0:
        shown = [min(2, level) for level in shown]
    last = max((note.start for note in midi.notes(song) if note.channel != midi.DRUMS), default=0)
    final, count = len(heard.bars) - 1, 0
    for index, (bar, level) in enumerate(zip(heard.bars, shown)):
        if not level:
            count = 0
            continue
        ahead = shown[index + 1] if index < final else 0
        way = "six" if bar.steps == 12 and bar.unit == 8 else beat
        if index == final and last - bar.start < quarter:  # It ends on a chord that is held: so do the drums.
            out += [(bar.start, bar.start + quarter // 4, drum, force) for drum, force in ((groove.KICK, 104), (groove.CRASH, 100))]
            break
        before = shown[index - 1] if index else 0
        fill = 0
        if index < final and ahead and count % 4 == 3:
            fill = 8 if ahead > level and bar.steps == 16 and beat not in groove.SOFT else 4 if ahead != level or count % 8 == 7 else 0
        crash = level == 3 and before < 3 and index > 0
        for step, drum, force in groove.bar(way, level, bar.steps, count, fill, crash, heard.strikes[index], rng):
            start = bar.start + round(fall(step, feel) * quarter / 4)
            if index < final or start <= last:
                out.append((start, start + quarter // 8, drum, force))
        count += 1
    return out


def add(song, text="", said=None, heard=None, seed=0, by=""):
    """(the song with drums, the drums alone, one line about them)."""
    heard = heard or listen(song)
    beat, power = chosen(text, heard, said)
    played = play(song, heard, beat, power, seed)
    if not played:
        raise midi.Trouble(T("Låten är för kort för att få trummor."))
    comment = T("Gjord i KLART OS på den egna datorn") + (f" · {by}" if by else "")
    track = midi.part(T("Trummor"), midi.DRUMS, played, 0)
    track.insert(1, (0, midi.said(1, comment)))
    whole = midi.without_drums(song)
    whole.tracks.append(track)
    time = [(tick, midi.said(kind, body)) for kind in (0x58, 0x51) for tick, body in midi.meta(song, kind)]
    alone = midi.Song(song.division, [[(0, midi.said(3, T("Trummor"))), *sorted(time, key=lambda item: item[0])], track])
    way = next((style.name for style in compose.STYLES.values() if style.beat == beat), "Pop")
    if heard.steps == 12:
        way = "6/8" if heard.bars[-1].unit == 8 else "Vals"
    return whole, alone, T(way)
