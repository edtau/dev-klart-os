#!/usr/bin/python3
"""A song in notes, heard: KLART's own simple instruments, so that a .mid can be listened to on a computer without
any music program or sound library. It is a sketch of the sound. The real one is chosen in a music program.

    python3 midisound.py song.mid            heard in mpv
    python3 midisound.py song.mid song.wav   written to a file

A program of its own: it counts while it plays, and no window has to wait for it. Nothing but Python, so everything
is done a whole tone at a time and not sample by sample.
"""
from array import array
from bisect import bisect_right
import math
from operator import add, mul
from pathlib import Path
import random
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import midi  # noqa: E402

RATE = 32000
TABLE = 1024
LONGEST = 15 * 60  # Seconds.
PIECE = RATE  # Samples counted at a time: a second.
ROOM = (.029, .037)  # Seconds before the sound comes back, from each side.

# A sound: (overtones at the stroke, overtones that stay, seconds to rise, seconds for the stroke to halve,
#           seconds for what stays to halve (0: as long as it is held), seconds to let go, how loud)
SAW = tuple(1 / n for n in range(1, 15))
SQUARE = tuple(1 / n if n % 2 else 0 for n in range(1, 16))
SOUNDS = {
    "piano": ((1, .6, .35, .25, .18, .1, .08, .05), (1, .3, .1, .05), .003, .12, .9, .12, .32),
    "klocka": ((1, 0, .5, .1, 0, .3, 0, .1), (1, 0, .12), .002, .1, .7, .5, .30),
    "orgel": ((1, .7, .4, .4, 0, .2, 0, .2), (1, .7, .4, .4, 0, .2, 0, .2), .012, 1, 0, .05, .32),
    "gitarr": ((1, .8, .6, .4, .3, .2, .15, .1, .06), (1, .35, .15, .05), .002, .09, .55, .09, .42),
    "dist": (SAW, (1, .8, .7, .5, .45, .3, .3, .2, .2, .1), .003, .3, 2.5, .05, .26),
    "bas": ((1, .7, .4, .25, .15, .1), (1, .45, .12), .004, .12, 1.4, .05, .36),
    "stråke": ((1, .5, .4, .3, .22, .15, .1, .07), (1, .5, .33, .22, .15, .1), .07, .5, 0, .16, .28),
    "blås": ((1, .8, .7, .5, .35, .22, .12), (1, .7, .45, .3, .15, .08), .03, .25, 0, .08, .34),
    "pipa": ((1, .25, .12, .05), (1, .2, .07), .04, .4, 0, .09, .30),
    "synt": (SAW, (1, .5, .33, .25, .15, .1, .05), .006, .18, 0, .07, .36),
    "fyrkant": (SQUARE, SQUARE[:9], .003, .2, 0, .03, .34),
    "matta": ((1, .4, .25, .1), (1, .4, .22, .12, .06), .3, .8, 0, .45, .36),
}
# General MIDI's families, eight sounds in each.
FAMILIES = ("piano", "klocka", "orgel", "gitarr", "bas", "stråke", "stråke", "blås", "blås", "pipa", "synt", "matta", "matta", "gitarr", "klocka", "matta")
ALONE = {21: "orgel", 29: "dist", 30: "dist", 46: "gitarr", 80: "fyrkant", 88: "matta", 89: "matta", 52: "matta", 53: "matta", 64: "blås", 65: "blås", 66: "blås"}


def family(program):
    return ALONE.get(program, FAMILIES[program // 8])


class Player:
    def __init__(self, rate=RATE):
        self.rate, self.tables, self.curves, self.waves, self.struck = rate, {}, {}, {}, {}
        self.chance, self.endings = random.Random(1), {}

    def table(self, overtones, top):
        """One turn of a wave, with no overtone higher than the rate can carry."""
        key = overtones, top
        if key not in self.tables:
            parts = [(n + 1, size) for n, size in enumerate(overtones[:max(1, top)]) if size]
            whole = sum(size for _n, size in parts)
            self.tables[key] = [sum(size * math.sin(2 * math.pi * n * i / TABLE) for n, size in parts) / whole ** .5 for i in range(TABLE)]
        return self.tables[key]

    def curve(self, half, count, rise):
        """How a tone dies away, after rising."""
        key = half, rise
        kept = self.curves.get(key, ())
        if len(kept) < count:
            up = max(1, int(rise * self.rate))
            fade = .5 ** (1 / (half * self.rate)) if half else 1
            level, kept = 1.0, []
            for i in range(int(count * 1.3)):
                kept.append(level * i / up if i < up else level)
                level *= fade
            self.curves[key] = kept
        return kept

    def tone(self, sound, pitch, count):
        """A tone long enough, before it is cut to its length. The same one is used again and again."""
        key = sound, pitch
        kept = self.waves.get(key, ())
        if len(kept) < count:
            stroke, stays, rise, quick, slow, _let, loud = SOUNDS[sound]
            count = int(count * 1.25)
            hertz = 440 * 2 ** ((pitch - 69) / 12)
            top = int(self.rate * .45 / hertz)
            pace, mask = hertz * TABLE / self.rate, TABLE - 1
            places = [int(i * pace) & mask for i in range(count)]
            bright, calm = self.table(stroke, top), self.table(stays, top)
            loud *= min(1.25, max(.6, (72 - pitch) / 60 + 1))  # High tones cut through by themselves.
            one = map(mul, map(bright.__getitem__, places), self.curve(quick, count, rise))
            two = map(mul, map(calm.__getitem__, places), self.curve(slow, count, rise))
            kept = [(a * .5 + b * .6) * loud for a, b in zip(one, two)]
            self.waves[key] = kept
        return kept

    def ending(self, count):
        if count not in self.endings:
            self.endings[count] = [1 - i / count for i in range(count)]
        return self.endings[count]

    def drum(self, drum):
        if drum not in self.struck:
            self.struck[drum] = strike(drum, self.rate, self.chance)
        return self.struck[drum]


def strike(drum, rate, chance):
    """A drum or a cymbal, from a tone that falls and noise."""
    def noise(seconds, half, high=0, loud=1.0):
        fade, level, before, out = .5 ** (1 / (half * rate)), loud, 0.0, []
        for _ in range(int(seconds * rate)):
            now = chance.uniform(-1, 1)
            out.append((now - before * high) * level)
            before, level = now, level * fade
        return out

    def fall(seconds, begin, end, half, loud=1.0):
        fade, level, turn, out = .5 ** (1 / (half * rate)), loud, 0.0, []
        for i in range(int(seconds * rate)):
            turn += (end + (begin - end) * math.exp(-i / rate * 28)) / rate
            out.append(math.sin(2 * math.pi * turn) * level)
            level *= fade
        return out

    def both(one, two):
        long, short = sorted((one, two), key=len, reverse=True)
        return [*map(add, long, short), *long[len(short):]]
    if drum in (35, 36):
        return both(fall(.32, 150, 48, .07, .95), noise(.012, .003, .5, .3))
    if drum in (38, 40):
        return both(noise(.26, .045, .6, .38), fall(.16, 260, 185, .035, .45))
    if drum == 39:
        return both(noise(.2, .04, .8, .36), [0] * int(.012 * rate) + noise(.03, .008, .8, .3))
    if drum in (37, 75, 76, 77):
        return both(fall(.06, 1900, 1650, .012, .3), noise(.02, .004, .5, .2))
    if drum in (41, 43, 45, 47, 48, 50):
        low = {41: 70, 43: 84, 45: 98, 47: 118, 48: 138, 50: 160}[drum]
        return both(fall(.42, low * 1.7, low, .1, .7), noise(.02, .005, .4, .15))
    if drum in (42, 44, 54, 70, 69, 82):
        return noise(.07, {70: .018, 69: .018, 54: .03}.get(drum, .012), .95, .17)
    if drum == 46:
        return noise(.34, .09, .95, .17)
    if drum in (49, 52, 55, 57):
        return noise(1.9, .38, .9, .22)
    if drum in (51, 59):
        return both(noise(.5, .1, .95, .09), fall(.5, 3300, 3290, .12, .045))
    if drum in (53, 56):
        return fall(.3, 820, 800, .06, .25)
    return both(fall(.16, 420, 330, .04, .35), noise(.01, .003, .3, .1))


def loudness(heard, seconds):
    """How loud the loudest quarter of a second ought to be, from what is struck and held then."""
    power = [0.0] * (int(seconds * 4) + 2)
    for start, end, _note, loud, size in heard:
        for quarter in range(int(start * 4), min(len(power), int(max(end, start + .1) * 4) + 1)):
            power[quarter] += (loud * size) ** 2
    return max(power) ** .5 or 1


class Score:
    """What is to be heard, and when: (start, end, note, how loud, the sound's own loudness)."""

    def __init__(self, song):
        changes, self.places, at, before = midi.tempos(song), [], 0.0, None
        for tick, tempo in changes:
            at += (tick - before[0]) * before[1] / song.division / 1e6 if before else 0
            before = tick, tempo
            self.places.append((tick, at, tempo))
        self.ticks, self.division = [tick for tick, _at, _tempo in self.places], song.division
        said = {0xC: {}, 7: {}, 10: {}}  # Programs, volumes and pans: the first each channel is given.
        for track in song.tracks:
            for _tick, body in track:
                if body[0] >> 4 == 0xC:
                    said[0xC].setdefault(body[0] & 15, body[1])
                elif body[0] >> 4 == 0xB and body[1] in (7, 10):
                    said[body[1]].setdefault(body[0] & 15, body[2])
        self.sounds = {channel: family(said[0xC].get(channel, 0)) for channel in range(16)}
        self.sides = {channel: 1 if said[10].get(channel, 64) < 56 else 2 if said[10].get(channel, 64) > 72 else 0 for channel in range(16)}
        self.notes = []
        for note in midi.notes(song):
            start, end = self.when(note.start), self.when(note.end)
            if start < LONGEST:
                loud = (note.velocity / 127) ** 1.5 * said[7].get(note.channel, 100) / 127
                drum = note.channel == midi.DRUMS
                self.notes.append((start, min(end, LONGEST), note, loud * 1.15 if drum else loud, .7 if drum else SOUNDS[self.sounds[note.channel]][6]))
        self.seconds = max(end for _start, end, *_ in self.notes) + 2
        self.gain = 30000 / max(.5, 1.8 * loudness(self.notes, self.seconds))

    def when(self, tick):
        begun, seconds, tempo = self.places[max(0, bisect_right(self.ticks, tick) - 1)]
        return seconds + (tick - begun) * tempo / self.division / 1e6


def render(song, rate=RATE):
    """The song a piece at a time, left and right after one another in 16 bits: it is heard from the first
    piece while the rest is counted."""
    score, player = Score(song), Player(rate)
    size, left_ = int(score.seconds * rate), list(reversed(score.notes))
    buses = [array("f") for _ in range(3)]  # The middle, and a little to each side.
    late = [int(seconds * rate) for seconds in ROOM]
    rooms = [array("f", bytes(4 * count)) for count in late]
    for begun in range(0, size, PIECE):
        count = min(PIECE, size - begun)
        while left_ and left_[-1][0] * rate < begun + count:
            start, end, note, loud, _size = left_.pop()
            if note.channel == midi.DRUMS:
                heard = player.drum(note.pitch)
            else:
                sound = score.sounds[note.channel]
                let = int(SOUNDS[sound][5] * rate)
                long = max(int((end - start) * rate), int(.03 * rate)) + let
                heard = player.tone(sound, note.pitch, long)[:long]
                heard[-let:] = map(mul, heard[-let:], player.ending(let))
            bus, at = buses[score.sides[note.channel]], int(start * rate) - begun
            if len(bus) < at + len(heard):
                bus.extend(array("f", bytes(4 * (at + len(heard) - len(bus)))))
            bus[at:at + len(heard)] = array("f", map(add, bus[at:at + len(heard)], map(loud.__mul__, heard)))
        now = []
        for index, bus in enumerate(buses):
            if len(bus) < count:
                bus.extend(array("f", bytes(4 * (count - len(bus)))))
            now.append(bus[:count])
            del bus[:count]
        out = array("h", bytes(4 * count))
        for index, (near, far) in enumerate(((now[1], now[2]), (now[2], now[1]))):
            side = array("f", map(add, now[0], map(add, map((.85).__mul__, near), map((.45).__mul__, far))))
            room = rooms[index] + side  # A small room: what is heard comes back a moment later.
            rooms[index] = room[-late[index]:]
            whole = map(int, map(score.gain.__mul__, map(add, side, map((.16).__mul__, room))))
            out[index::2] = array("h", [32767 if value > 32767 else -32767 if value < -32767 else value for value in whole])
        yield out


def heading(frames, rate):
    """A WAV file's first bytes. Its length is known before it is counted, so a player can show it."""
    size = frames * 4
    return struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", 36 + size, b"WAVEfmt ", 16, 1, 2, rate, rate * 4, 4, 16, b"data", size)


def write(song, out, rate=RATE):
    out.write(heading(int(Score(song).seconds * rate), rate))
    for piece in render(song, rate):
        if sys.byteorder == "big":
            piece.byteswap()
        out.write(piece.tobytes())


def play(path):
    """In mpv, which begins at once. When it is closed the rest is not counted."""
    song = midi.read(path)
    player = subprocess.Popen(["mpv", "--player-operation-mode=pseudo-gui", f"--force-media-title={Path(path).stem}", "-"], stdin=subprocess.PIPE)
    try:
        write(song, player.stdin)
        player.stdin.close()
    except BrokenPipeError:
        pass
    return player.wait()


if __name__ == "__main__":
    try:
        if len(sys.argv) > 2:
            with open(sys.argv[2], "wb") as target:
                write(midi.read(sys.argv[1]), target)
        else:
            sys.exit(play(sys.argv[1]))
    except (midi.Trouble, OSError) as err:
        sys.exit(str(err))
