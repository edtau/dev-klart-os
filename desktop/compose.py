"""Songs in notes, made on this computer: a whole one from a description, or drums to one the person has.

The language model the person already has (ai.py) decides what the song is: its way of playing, key, tempo, chords,
the line to remember, and the order of its parts. It is asked for a small form, never for hundreds of notes, which
small models get wrong. KLART plays it: melody, chords, bass and drums follow rules that hold whatever it answers.
Without a model KLART fills in the form itself, from the words it knows. What the person wrote goes before both.

What comes out is a .mid, a track for each instrument (midi.py). No GTK here.
"""
from dataclasses import dataclass, field
import json
import random
import re

import groove
from groove import fall
from lang import T
import midi
from midi import Trouble

TICKS = 480  # To a quarter note: what most programs use themselves.
STEP = TICKS // 4
USUAL, LONGEST = 150, 600  # Seconds of a song nobody has said the length of, and the longest.

# ---------------------------------------------------------------------- what KLART can play
# General MIDI's number, and the words that ask for it.
INSTRUMENTS = {
    "piano": (0, r"piano\w*|flygel\w*"), "elpiano": (4, r"elpiano\w*|rhodes|electric piano"), "klockspel": (9, r"klockspel|glockenspiel"),
    "speldosa": (10, r"speldosa\w*|music ?box"), "vibrafon": (11, r"vibrafon\w*|vibraphone"), "marimba": (12, r"marimba"),
    "orgel": (16, r"orgel\w*|hammond\w*|organ"), "dragspel": (21, r"dragspel\w*|accordion"), "munspel": (22, r"munspel\w*|harmonica"),
    "gitarr": (25, r"(?:akustisk )?gitarr\w*|(?:acoustic )?guitars?"), "elgitarr": (27, r"elgitarr\w*|electric guitars?"),
    "distad gitarr": (30, r"dist(?:ad|ade|orted|ortion)?\b(?: el)? ?(?:gitarr\w*|guitars?)"),
    "fiol": (40, r"fiol\w*|violin\w*|fiddle"), "cello": (42, r"cello\w*"), "harpa": (46, r"harpa\w*|harp"),
    "stråkar": (48, r"stråk\w*|strings"), "kör": (52, r"kör\w*|choir"), "trumpet": (56, r"trumpet\w*"), "blås": (61, r"blås\w*|brass|horns"),
    "saxofon": (66, r"sax\w*"), "flöjt": (73, r"flöjt\w*|flute"), "synt": (81, r"synt\w*|synth\w*"), "matta": (89, r"pad"),
    "fyrkantsvåg": (80, r"8-?bit\w*|chip ?\w*"),
}
CHORDS = {"piano", "elpiano", "orgel", "dragspel", "gitarr", "elgitarr", "distad gitarr", "harpa", "vibrafon", "marimba", "synt"}
CARPET = {"stråkar", "kör", "matta", "blås"}
GM = {"kontrabas": 32, "elbas": 33, "plockad bas": 34, "synthbas": 38, **{name: number for name, (number, _words) in INSTRUMENTS.items()}}


@dataclass(frozen=True)
class Style:
    """One way of playing. tempo is the lowest, the usual and the highest."""
    name: str
    words: str
    beat: str
    tempo: tuple
    lead: str
    comp: str
    pad: str
    bass: str
    hands: str  # How the chords are played (STRUM), and the bass (bass_line).
    walk: str
    minor: bool = False
    major: tuple = ("I V vi IV", "I vi IV V", "I IV vi V")
    dark: tuple = ("i VI III VII", "i iv VI V", "i VII VI VII")
    beats: int = 4
    unit: int = 4


STYLES = {
    "pop": Style("Pop", r"pop\w*|radio\w*|schlager\w*", "pop", (88, 112, 132), "synt", "piano", "matta", "elbas", "åttondel", "följ"),
    "rock": Style("Rock", r"rock\w*|indie\w*", "rock", (96, 126, 156), "elgitarr", "distad gitarr", "orgel", "plockad bas", "driv", "åttondel",
                  major=("I IV V IV", "I bVII IV I", "vi IV I V"), dark=("i VII VI VII", "i III VII iv", "i VI VII i")),
    "punk": Style("Punk", r"punk\w*", "punk", (160, 180, 204), "distad gitarr", "distad gitarr", "", "plockad bas", "driv", "åttondel",
                  major=("I V vi IV", "I IV V V")),
    "metal": Style("Metal", r"metal\w*|hårdrock\w*|heavy\w*|hard rock", "metal", (110, 146, 190), "distad gitarr", "distad gitarr", "kör", "plockad bas",
                   "driv", "åttondel", True, dark=("i VI VII i", "i bII i VII", "i iv VI V")),
    "ballad": Style("Ballad", r"ballad\w*|kärlekslåt\w*|love song|lugn\w*|calm|slow|sorgs?\w*|ledsen|sad|vemodig\w*|melankolisk\w*", "ballad", (60, 74, 90),
                    "flöjt", "piano", "stråkar", "elbas", "brutet", "lång", major=("I V vi IV", "I iii IV V", "I vi IV V")),
    "house": Style("House", r"house|techno|edm|trance|club\w*|klubb\w*|dance|dansgolv\w*|eurodance|elektronisk\w*|electronic", "house", (118, 126, 140),
                   "synt", "synt", "matta", "synthbas", "utanför", "mellan", True, dark=("i VI III VII", "i i VI VII", "i VII VI iv")),
    "synt": Style("Synt", r"synt\w*|synth\w*|80-?tal\w*|åttiotal\w*|80s|eighties|retro\w*", "synt", (96, 116, 132), "synt", "synt", "matta", "synthbas", "arpeggio",
                  "åttondel", True),
    "hiphop": Style("Hiphop", r"hip ?-?hop\w*|rap\w*|trap|lo-?fi\w*|beats?|boom ?bap", "hiphop", (72, 88, 100), "elpiano", "elpiano", "matta", "elbas", "gles",
                    "gles", True, dark=("i VI iv v", "i iv i VII", "iv v i i")),
    "funk": Style("Funk", r"funk\w*|soul\w*|groov\w*|r ?& ?b", "funk", (92, 104, 118), "saxofon", "elgitarr", "blås", "elbas", "stick", "följ", True,
                  major=("I7 IV7 I7 V7",), dark=("i7 IV7 i7 IV7", "i7 i7 iv7 v7")),
    "disco": Style("Disco", r"disco\w*|70-?tal\w*|sjuttiotal\w*|70s", "disco", (110, 118, 126), "stråkar", "elgitarr", "stråkar", "elbas", "stick", "oktav", True,
                   dark=("i VII VI v", "i iv VII III", "i VI iv v")),
    "jazz": Style("Jazz", r"jazz\w*|swing\w*|storband\w*|big ?band", "jazz", (96, 138, 190), "saxofon", "piano", "", "kontrabas", "gles", "gående",
                  major=("Imaj7 vi7 ii7 V7", "iii7 VI7 ii7 V7", "ii7 V7 Imaj7 VI7"), dark=("i7 iv7 VII7 IIImaj7", "i7 VImaj7 iio7 V7")),
    "blues": Style("Blues", r"blues\w*|shuffle|boogie\w*", "blues", (70, 104, 132), "munspel", "gitarr", "orgel", "elbas", "fjärdedel", "gående",
                   major=("I7 I7 I7 I7 IV7 IV7 I7 I7 V7 IV7 I7 V7",), dark=("i7 i7 i7 i7 iv7 iv7 i7 i7 VI7 V7 i7 V7",)),
    "reggae": Style("Reggae", r"reggae\w*|ska|dub", "reggae", (68, 78, 92), "orgel", "elgitarr", "orgel", "elbas", "bakslag", "gles",
                    major=("I V vi IV", "I IV I V", "I ii I ii")),
    "country": Style("Country", r"country\w*|western\w*|bluegrass|americana", "country", (88, 108, 132), "fiol", "gitarr", "", "kontrabas", "växel", "växel",
                     major=("I IV I V", "I I IV V", "I V IV I")),
    "latin": Style("Latin", r"latin\w*|bossa\w*|samba\w*|salsa\w*|rumba|tango\w*", "latin", (100, 124, 140), "flöjt", "gitarr", "", "kontrabas", "synkop", "växel",
                   major=("Imaj7 vi7 ii7 V7", "Imaj7 ii7 iii7 ii7"), dark=("i7 iv7 V7 i7", "i7 VI7 V7 i7")),
    "dansband": Style("Dansband", r"dansband\w*|foxtrot|bugg\w*", "dans", (116, 132, 152), "saxofon", "elgitarr", "orgel", "elbas", "växel", "växel",
                      major=("I vi IV V", "I I IV V", "I IV V I")),
    "visa": Style("Folkvisa", r"visa\b|visor|vis[-a]?\w*pop|folk\w*|trubadur\w*|singer.?songwriter|midsommar\w*", "ballad", (84, 100, 120), "flöjt", "gitarr", "", "kontrabas",
                  "växel", "lång", major=("I IV V I", "I V vi IV", "I vi ii V")),
    "vals": Style("Vals", r"vals\w*|waltz\w*|tretakt\w*|3/4", "pop", (84, 126, 168), "dragspel", "gitarr", "stråkar", "kontrabas", "vals", "lång", beats=3,
                  major=("I V V I", "I IV V I", "I vi ii V")),
    "vaggvisa": Style("Vaggvisa", r"vaggvis\w*|godnatt\w*|lullaby", "", (60, 72, 84), "speldosa", "harpa", "stråkar", "", "brutet", "", beats=3,
                      major=("I IV I V", "I vi IV V")),
    "film": Style("Filmmusik", r"film\w*|episk\w*|epic|orkest\w*|orchest\w*|symfoni\w*|äventyr\w*|cinematic|dramatisk\w*|klassisk\w*|classical", "film", (72, 96, 130),
                  "fiol", "stråkar", "kör", "cello", "driv", "lång", True, dark=("i VI III VII", "i v VI iv", "i VI iv V")),
    "ambient": Style("Ambient", r"ambient\w*|rymd\w*|space|svävande|meditati\w*|drömsk\w*|dreamy", "", (56, 68, 84), "synt", "elpiano", "matta", "synthbas", "brutet",
                     "lång", major=("Imaj7 IVmaj7 vi7 IVmaj7", "I iii IV iv"), dark=("i7 VImaj7 IIImaj7 VII",)),
    "chip": Style("Spelmusik", r"chip ?\w*|8-?bit\w*|amiga\w*|c64|commodore\w*|nintendo|tv-?spel\w*|spelmusik|video ?games?|game music", "chip", (110, 138, 168),
                  "fyrkantsvåg", "fyrkantsvåg", "", "synthbas", "arpeggio", "oktav", True, dark=("i VI VII i", "i VII VI V", "i III VII iv")),
}
# Words that say how and not what. They choose when no way of playing is named.
MOODS = ((r"glad\w*|happy|cheerful|munter\w*|solig\w*|sommar\w*|summer|upplyft\w*", False, 1.06), (r"fartig\w*|snabb\w*|fast|energi\w*|upbeat|röjig\w*", None, 1.15),
         (r"lugn\w*|calm|långsam\w*|slow|stilla|mjuk\w*|soft|varsam\w*", None, .86), (r"sorg\w*|ledsen|sad|vemodig\w*|melanko\w*|höst\w*|ensam\w*", True, .9),
         (r"mörk\w*|dark|hotfull\w*|dyster\w*|kuslig\w*|skräck\w*|arg\w*|angry", True, 1), (r"kärlek\w*|love|romantisk\w*", False, .95))

ROOTS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11, "H": 11}
FLATS = {5, 10, 3, 8, 1}  # Major keys written with flats.
MAJOR, MINOR = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 8, 10)
KINDS = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10), "sus2": (0, 2, 7), "sus4": (0, 5, 7),
         "dim": (0, 3, 6), "m7b5": (0, 3, 6, 10), "aug": (0, 4, 8), "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9), "add9": (0, 4, 7, 14), "5": (0, 7)}
SPELLED = {"min": "m", "mi": "m", "-": "m", "min7": "m7", "-7": "m7", "maj": "", "M": "", "M7": "maj7", "Δ": "maj7", "maj9": "maj7", "9": "7", "13": "7", "11": "7",
           "m9": "m7", "m11": "m7", "sus": "sus4", "7sus4": "sus4", "°": "dim", "o": "dim", "o7": "m7b5", "dim7": "m7b5", "ø": "m7b5", "+": "aug", "add2": "add9", "2": "sus2"}
ROMAN = {"i": 0, "ii": 1, "iii": 2, "iv": 3, "v": 4, "vi": 5, "vii": 6}


@dataclass(frozen=True)
class Key:
    root: int
    minor: bool

    @property
    def scale(self):
        return tuple((self.root + step) % 12 for step in (MINOR if self.minor else MAJOR))

    @property
    def sharps(self):
        """Sharps, or flats below zero: what the key signature says."""
        major = (self.root + 3) % 12 if self.minor else self.root
        count = major * 7 % 12
        return count - 12 if count > 6 or major in FLATS else count

    def said(self):
        """Ass-dur, Giss-moll: as it is usually written, with no more signs than it needs."""
        name = (("C", "Ciss", "D", "Ess", "E", "F", "Fiss", "G", "Giss", "A", "B", "H") if self.minor else
                ("C", "Dess", "D", "Ess", "E", "F", "Fiss", "G", "Ass", "A", "B", "H"))[self.root]
        return T("-".join((name, "moll" if self.minor else "dur")))


@dataclass(frozen=True)
class Chord:
    root: int
    kind: str = ""

    @property
    def tones(self):
        return tuple((self.root + step) % 12 for step in KINDS[self.kind])


def key_of(text):
    """A key as people and models write it: A minor, Am, a-moll, C-dur, F# major. None when it is not one."""
    found = re.fullmatch(r"\s*([A-Ha-h])\s*(#|♯|b|♭|iss|ess|ss| sharp| flat)?\s*[- ]?\s*(major|minor|maj|min|dur|moll|m|M)?\s*", str(text or ""))
    if not found:
        return None
    root = ROOTS[found[1].upper()] + {"#": 1, "♯": 1, "iss": 1, " sharp": 1, "b": -1, "♭": -1, "ess": -1, "ss": -1, " flat": -1}.get(found[2], 0)
    return Key(root % 12, found[3] in ("minor", "min", "moll", "m"))


def chord(text, key):
    """A chord by its name (F#m7, C/E) or by its place in the key (vi, bVII, V7). None when it is neither."""
    text = str(text).strip().split("/")[0].replace("♯", "#").replace("♭", "b")
    roman = re.fullmatch(r"([b#]?)(VII|VI|V|IV|III|II|I|vii|vi|v|iv|iii|ii|i)(.*)", text)
    named = re.fullmatch(r"([A-H])([#b]?)(.*)", text)
    if roman and not (named and text[0] in "ABCDEFGH"):
        scale = MINOR if key.minor else MAJOR
        root = key.root + scale[ROMAN[roman[2].lower()]] + {"b": -1, "#": 1, "": 0}[roman[1]]
        if roman[1] == "b" and key.minor and roman[2].lower() in ("iii", "vi", "vii"):
            root += 1  # Already low in minor: bVII there is VII.
        rest = roman[3]
        small = roman[2].islower()
        kind = SPELLED.get(rest, rest)
        if small and kind in ("", "7", "6"):
            kind = "m" + kind
    elif named:
        root, kind = ROOTS[named[1]] + {"b": -1, "#": 1, "": 0}[named[2]], SPELLED.get(named[3].strip(), named[3].strip())
    else:
        return None
    return Chord(root % 12, kind) if kind in KINDS else None


# ---------------------------------------------------------------------- the song as it is thought out
PARTS = ("intro", "vers", "stick", "refräng", "brygga", "solo", "slut")
IN_ENGLISH = {"intro": "intro", "verse": "vers", "prechorus": "stick", "chorus": "refräng", "bridge": "brygga", "solo": "solo", "outro": "slut"}
NAMES = {"intro": "Intro", "vers": "Vers", "stick": "Stick", "refräng": "Refräng", "brygga": "Brygga", "solo": "Solo", "slut": "Slut"}
FORMS = ("refräng", "vers refräng", "vers refräng slut", "intro vers refräng slut", "intro vers refräng vers refräng slut",
         "intro vers refräng vers refräng brygga refräng slut", "intro vers refräng vers refräng brygga refräng refräng slut",
         "intro vers vers refräng vers refräng brygga refräng refräng slut", "intro vers stick refräng vers stick refräng solo brygga refräng refräng slut")


@dataclass
class Plan:
    """What a song is, before anyone plays it."""
    style: str
    key: Key
    tempo: int
    chords: dict  # Part -> chords, each a bar long.
    order: list
    hooks: dict = field(default_factory=dict)  # Part -> steps in the scale the melody begins with.
    lead: str = ""
    comp: str = ""
    pad: str = ""
    bass: str = ""
    beat: str = ""
    melody: bool = True
    seed: int = 0
    by: str = ""  # The model that thought it out, or "" when KLART did.

    @property
    def way(self):
        return STYLES[self.style]

    def bars(self, name):
        """How many bars a part has. Fast songs have twice as many, and a blues goes its twelve."""
        usual = {"intro": 4, "stick": 4, "slut": 4}.get(name, 8)
        if self.style == "blues" and name not in ("intro", "slut"):
            return 12
        return usual * (2 if self.bar_seconds < 1.62 and name not in ("intro", "slut") else 1)

    @property
    def bar_seconds(self):
        return self.way.beats * 60 / self.tempo

    def seconds(self, order=None):
        return sum(self.bars(name) for name in order or self.order) * self.bar_seconds

    def said(self):
        return f"{T(self.way.name)} · {self.key.said()}"


def has(words, text):
    return re.search(rf"(?<![\wåäö])(?:{words})(?![\wåäö])", text, re.I)


def named(text):
    """The way of playing the words ask for, or "". The first one said, and a way of playing before a mood."""
    found = [(hit.start(), key) for key, style in STYLES.items() if (hit := has(style.words, text))]
    firm = [item for item in found if item[1] != "ballad" and not (item[1] == "synt" and len(found) > 1)]
    return min(firm or found)[1] if found else ""


def instruments(text):
    """Instruments in the order they are said. Each word counts once: elgitarr is not a gitarr too."""
    out, taken = [], []
    for name, (_number, words) in sorted(INSTRUMENTS.items(), key=lambda item: -len(item[1][1])):
        for hit in re.finditer(rf"(?<![\wåäö])(?:{words})(?![\wåäö])", text, re.I):
            if not any(begin < hit.end() and hit.start() < end for begin, end in taken):
                taken.append(hit.span())
                out.append((hit.start(), name))
    return list(dict.fromkeys(name for _at, name in sorted(out)))


NOT = r"(?:utan|inga|ingen|inte|no|without)\s+(?:\w+\s+(?:och|eller|or|and)\s+)?"


def without(text, words):
    return has(NOT + "(?:" + words + ")", text)


def wishes(text):
    """What the person's own words settle: {field: value}. These go before what a model thinks."""
    out = {}
    if found := re.search(r"(?<!\d)(\d{2,3})\s*(?:bpm|slag)", text, re.I):
        out["tempo"] = max(40, min(240, int(found[1])))
    if found := re.search(r"(?<![\wåäö])([A-Ha-h](?:iss|ess|ss|#|b)?)[- ](dur|moll|major|minor)\b", text):
        out["key"] = key_of(f"{found[1]}-{found[2]}")
    elif has(r"i moll|minor key", text):
        out["minor"] = True
    elif has(r"i dur|major key", text):
        out["minor"] = False
    if style := named(text):
        out["style"] = style
    silent = {name for name, words in (("beat", r"trummor|trumma|slagverk|drums"), ("bass", r"bas|basgång|bass"), ("melody", r"melodi|sång|melody"),
                                       ("comp", r"ackord|komp|chords")) if without(text, words)}
    alone = has(r"pianomusik|pianostycke|pianolåt|solopiano|(?:bara|endast|only|solo) piano|piano (?:solo|music|piece)", text)
    if alone:
        silent |= {"beat", "bass", "pad"}
        out.update(lead="piano", comp="piano")
    out["silent"] = silent
    heard = [name for name in instruments(text) if not alone]
    for name in heard:
        for place, can in (("comp", CHORDS), ("pad", CARPET), ("lead", set(INSTRUMENTS) - {"matta"})):
            if name in can and place not in out:
                out[place] = name
                break
    return out


def mood(text):
    """(minor or None, how much faster than usual) from words for how it should feel."""
    minor, faster = None, 1.0
    for words, dark, pace in MOODS:
        if has(words, text):
            minor = dark if dark is not None and minor is None else minor
            faster *= pace
    return minor, max(.7, min(1.35, faster))


# ---------------------------------------------------------------------- asking the model
def form():
    """What the model fills in. Ollama holds it to this (ai.Ollama.chat's form)."""
    chords = {"type": "array", "items": {"type": "string"}, "minItems": 4, "maxItems": 8}
    line = {"type": "array", "items": {"type": "integer", "minimum": -3, "maximum": 10}, "minItems": 5, "maxItems": 9}
    return {"type": "object", "properties": {
        "style": {"type": "string", "enum": list(STYLES)},
        "key": {"type": "string", "enum": [f"{root} {mode}" for mode in ("major", "minor") for root in
                                           ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")]},
        "tempo": {"type": "integer", "minimum": 50, "maximum": 200},
        "verse_chords": chords, "chorus_chords": chords, "bridge_chords": chords,
        "verse_melody": line, "chorus_melody": line,
        "order": {"type": "array", "items": {"type": "string", "enum": list(IN_ENGLISH)}, "minItems": 4, "maxItems": 12}},
        "required": ["style", "key", "tempo", "verse_chords", "chorus_chords", "bridge_chords", "verse_melody", "chorus_melody", "order"]}


ASK = """You are a songwriter. Plan one whole song from the description and answer with the JSON form only.
- style: the one that fits best. visa is a Swedish folk song, dansband is Swedish dance band music, film is film music, chip is old game music.
- key and tempo (beats per minute) that fit the feeling. Sad and dark songs are in minor, happy ones in major.
- verse_chords, chorus_chords, bridge_chords: four or eight chord names, one for each bar, such as Am F C G. They belong to the key. The chorus differs from the verse.
- verse_melody, chorus_melody: the opening line as steps in the scale: 1 is the key's first note, 8 the same an octave up, 0 and below are under it. Mostly small steps, one leap. The chorus lies higher and is easy to remember.
- order: the parts from beginning to end."""


def messages(text):
    return [{"role": "system", "content": ASK}, {"role": "user", "content": text.strip()[:600]}]


def answer(text):
    """The form in a model's answer, or {}. Some write a few words around it."""
    found = re.search(r"\{.*\}", text or "", re.S)
    try:
        read = json.loads(found[0]) if found else {}
    except ValueError:
        return {}
    return read if isinstance(read, dict) else {}


def whole(value, low, high):
    try:
        return max(low, min(high, int(float(value))))
    except (TypeError, ValueError, OverflowError):
        return None


def row(value):
    return value if isinstance(value, list) else re.split(r"[\s,|–-]+", value) if isinstance(value, str) else []


def fitting(chords, key):
    """The key most of the chords' tones belong to: the one that was said, unless another is clearly better."""
    def outside(one):
        return sum(tone not in one.scale for item in chords for tone in item.tones[:3]) + (one.root not in {item.root for item in chords})
    best = min((Key(root, minor) for minor in (key.minor, not key.minor) for root in range(12)), key=outside)
    return best if outside(best) + len(chords) // 2 < outside(key) else key


def plan(text, said=None, seconds=None, seed=0, by=""):
    """The song thought out: what the person wrote, then what the model said that holds, then KLART's own choice."""
    said, mine, rng = said or {}, wishes(text), random.Random(seed)
    style = mine.get("style") or (said.get("style") if said.get("style") in STYLES else "") or "pop"
    way, (dark, pace) = STYLES[style], mood(text)
    thought = key_of(said.get("key"))
    minor = mine.get("minor", thought.minor if thought else dark if dark is not None else way.minor)
    key = mine.get("key") or (Key(thought.root, minor) if thought else Key(rng.choice((9, 4, 2, 11, 7, 0) if minor else (0, 7, 2, 5, 9, 10)), minor))
    low, usual, high = way.tempo
    tempo = mine.get("tempo")
    if not tempo:
        heard = whole(said.get("tempo"), 40, 240)
        tempo = heard if heard and low * .85 <= heard <= high * 1.15 else round(max(low * .9, min(high * 1.08, usual * pace * rng.uniform(.96, 1.04))))

    def written(name):
        return [found for item in row(said.get(name))[:16] if (found := chord(item, key))]
    told = {"vers": written("verse_chords"), "refräng": written("chorus_chords"), "brygga": written("bridge_chords")}
    if "key" not in mine and "minor" not in mine and len(told["vers"]) + len(told["refräng"]) >= 6:
        key = fitting(told["vers"] + told["refräng"], key)
    own = list(way.dark if key.minor else way.major)
    rng.shuffle(own)
    bridge = ("iv VI III VII", "VI VII i i") if key.minor else ("vi IV I V", "ii IV V V", "IV V iii vi")

    def given_or(name, which):
        given = told[name]
        if len(given) >= 3 and not (style == "blues" and name != "brygga"):
            return given[:8] if len(given) >= 8 else given[:4] if len(given) >= 4 else given + given[:1]
        return [chord(item, key) for item in which.split()]
    chords = {"vers": given_or("vers", own[0]), "refräng": given_or("refräng", own[1 % len(own)]), "brygga": given_or("brygga", rng.choice(bridge))}
    fifth = chord("V", key)
    chords.update(intro=chords["vers"], solo=chords["refräng"], stick=[chord("iv" if key.minor else "IV", key), chords["vers"][0], chord("iv" if key.minor else "ii", key), fifth],
                  slut=[*chords["refräng"][:3], Chord(key.root, "m" if key.minor else "")])
    silent = mine["silent"]
    made = Plan(style, key, tempo, chords, [], lead=mine.get("lead") or way.lead, comp="" if "comp" in silent else mine.get("comp") or way.comp,
                pad="" if "pad" in silent else mine.get("pad") or way.pad, bass="" if "bass" in silent else way.bass, beat="" if "beat" in silent else way.beat,
                melody="melody" not in silent, seed=seed, by=by)
    for name, place in (("vers", "verse_melody"), ("refräng", "chorus_melody")):
        line = [step for item in row(said.get(place))[:12] if (step := whole(item, -4, 12)) is not None]
        if len(line) >= 4 and len(set(line)) >= 3:
            made.hooks[name] = line
    order = [IN_ENGLISH.get(str(item).lower(), "") for item in row(said.get("order"))]
    made.order = shaped(made, [name for name in order if name], seconds)
    return made


def shaped(made, order, seconds):
    """The parts in order, as long as was asked for. What the model said, when it is a song of that length."""
    def good(parts):
        return "refräng" in parts and "vers" in parts and len(parts) >= 4
    if order and good(order):
        if "slut" in order:
            order = [name for name in order if name != "slut"] + ["slut"]
        order = [name for at, name in enumerate(order) if name != "intro" or at == 0]
        length = made.seconds(order)
        if abs(length - seconds) < seconds * .15 if seconds else 75 <= length <= 330:
            return order
    target = seconds or USUAL
    forms = [form_.split() for form_ in FORMS]
    longest = forms[-1]
    while made.seconds(longest) < target:  # Long songs go round once more before the bridge.
        longest = [*longest[:1], "vers", "refräng", *longest[1:]]
        forms.append(longest)
    return min(forms, key=lambda parts: abs(made.seconds(parts) - target))


# ---------------------------------------------------------------------- the melody
CALM = ((0, 8), (0, 6, 8), (0, 4, 8), (0, 8, 12), (0, 6, 12))
USUALLY = ((0, 4, 6, 8, 12), (0, 3, 6, 8, 12), (0, 4, 8, 10, 12), (0, 6, 8, 12, 14), (2, 4, 6, 8, 12), (0, 2, 4, 8, 12))
BUSY = ((0, 2, 4, 6, 8, 12), (0, 3, 6, 8, 11, 14), (0, 2, 4, 8, 10, 12, 14), (0, 2, 3, 4, 8, 10, 12), (0, 3, 4, 6, 8, 12, 14))
LAST = ((0,), (0, 4), (0, 2, 4))  # A line that ends: and then it breathes.
IN_THREE = (((0, 8), (0, 4, 8), (0, 6, 8)), ((0, 4, 8), (0, 4, 6, 8), (0, 2, 4, 8)), ((0, 2, 4, 6, 8), (0, 4, 6, 8, 10)), ((0,), (0, 4)))


def scale(key, over):
    """The key's tones while a chord sounds: a tone next to one of the chord's own gives way to it."""
    tones = set(key.scale)
    for tone in over.tones:
        if tone not in tones:
            tones -= {(tone + 1) % 12, (tone - 1) % 12} - set(over.tones)
            tones.add(tone)
    return sorted(tones)


def near(pitch, tones, before=None):
    """The closest pitch that is one of the tones, and no further than it must be from the one before."""
    before = pitch if before is None else before
    return min((other for other in range(pitch - 7, pitch + 8) if other % 12 in tones),
               key=lambda other: abs(other - pitch) + .7 * max(0, abs(other - before) - 2))


def steps_from(key, tonic, step):
    """A step in the scale as a pitch: 1 is tonic, 8 an octave above it."""
    octave, place = divmod(step - 1, 7)
    return tonic + 12 * octave + (MINOR if key.minor else MAJOR)[place]


def wander(rng, count, start, low, high):
    """A line of steps that can be sung: small steps, now and then a leap that is taken back."""
    out, at, leap = [start], start, 0
    while len(out) < count:
        move = -leap // abs(leap) if leap else rng.choice((-1, 1, -1, 1, 0, 2, -2, 1, -1, 3, 4, -3))
        if not low <= at + move <= high:
            move = -move
        leap = move if abs(move) > 2 else 0
        at = max(low, min(high, at + move))
        out.append(at)
    return out


def melody(made, name, chords, rng, busy=None):
    """A part's melody: [(step, steps long, pitch, velocity), ...]. A motif of two bars that is answered, comes
    back, and ends: what makes a line easy to remember is that it returns."""
    steps = made.way.beats * 4
    fast = made.tempo * (1 if busy is None else 1 / busy)
    sets = IN_THREE if steps == 12 else (CALM, USUALLY, BUSY, LAST)
    pool = sets[0] if fast > 150 or made.style in ("ambient", "vaggvisa", "film") else sets[1] if fast > 84 else sets[1] + sets[2]
    if name == "refräng" and pool is not sets[0]:
        pool = sets[1] + sets[0][:2]
    if name == "solo":
        pool = sets[2]
    first, second = rng.choice(pool), rng.choice(pool)
    answer_ = rng.choice(pool)
    ends = rng.choice(sets[3])
    hook = made.hooks.get(name)
    start = {"refräng": 5, "brygga": 3, "solo": 5}.get(name, rng.choice((1, 3, 5)))
    low, high = {"refräng": (1, 10), "solo": (1, 12)}.get(name, (-2, 7))
    motif = list(hook or [])[:len(first) + len(second)]
    if len(motif) < len(first) + len(second):
        more = wander(rng, len(first) + len(second) - len(motif) + 1, motif[-1] if motif else start, low, high)
        motif += more[1:] if motif else more[:len(first) + len(second)]
    if name == "refräng" and hook and sum(motif) / len(motif) < 3:
        motif = [step + 3 for step in motif]
    tonic, out, before = 60 + made.key.root, [], None
    for at in range(len(chords)):
        place, closing = at % 4, at % 4 == 3
        last = at == len(chords) - 1
        rhythm = ends if closing and (at % 8 == 7 or last or name == "refräng") else answer_ if closing else (first, second)[place % 2]
        shift = 0 if at % 4 < 2 else rng.choice((-1, 0, 1)) if name != "refräng" else 0
        line = motif[:len(first)] if place % 2 == 0 else motif[len(first):]
        if closing:
            line = line[-1:] + [line[-1] - 1, line[-1] - 2, line[-1] - 1, *line]
        over, tones = chords[at], scale(made.key, chords[at])
        for index, step in enumerate(rhythm):
            until = rhythm[index + 1] if index + 1 < len(rhythm) else steps
            long = until - step
            if index + 1 == len(rhythm) and closing:
                long = min(long, 8 if steps == 16 else 6) if not last else max(4, long - 4)
            elif long > 2:
                long -= rng.choice((0, 0, 1))
            pitch = steps_from(made.key, tonic, line[index % len(line)] + shift)
            strong = step % (8 if steps == 16 else 12) == 0 or until - step >= 4
            if closing and index + 1 == len(rhythm):  # An end rests on the chord, and a part's on its root or third.
                pitch = near(pitch, over.tones[:2] if last else over.tones[:3], before)
            else:
                pitch = near(pitch, over.tones[:3] if strong else tones, before)
            before = pitch
            force = 84 + (10 if step == 0 else 4 if step % 4 == 0 else 0) + (8 if name == "refräng" else 0) + rng.randint(-5, 5)
            out.append((at * steps + step, long, pitch, force))
    # In the octave where it is sung, and the chorus over the verse.
    middle, wanted = sum(pitch for _step, _long, pitch, _force in out) / len(out), {"refräng": 73, "solo": 74, "brygga": 71}.get(name, 68)
    octave = 12 * round((wanted - middle) / 12)
    return [(step, long, pitch + octave, force) for step, long, pitch, force in out]


def second(line, key, chords, steps):
    """A voice a third under the melody, on the chord where it rests."""
    out = []
    for step, long, pitch, force in line:
        over = chords[min(len(chords) - 1, step // steps)]
        tones = scale(key, over)
        under = [other for other in range(pitch - 9, pitch - 2) if other % 12 in (over.tones if long >= 4 else tones)]
        if under:
            out.append((step, long, min(under, key=lambda other: abs(other - (pitch - 4))), force - 16))
    return out


# ---------------------------------------------------------------------- chords and bass
def voiced(chords, low=50, high=69):
    """Each chord's pitches, placed so that as little as possible moves from one to the next."""
    out, before = [], None
    for item in chords:
        tones, ways = item.tones[:4], []
        for turn in range(len(tones)):
            lifted = tones[turn:] + tones[:turn]
            base = low + (lifted[0] - low) % 12
            for octave in (0, 12):
                pitches = [base + octave]
                for tone in lifted[1:]:
                    pitches.append(pitches[-1] + ((tone - pitches[-1]) % 12 or 12))
                if pitches[-1] <= high + 5:
                    ways.append(pitches)
        middle = (low + high) / 2
        ways = ways or [[low + (tone - low) % 12 for tone in tones]]
        before = min(ways, key=lambda way: sum(min(abs(one - other) for other in before) for one in way) if before else abs(sum(way) / len(way) - middle))
        out.append(sorted(before))
    return out


# How a bar of chords is struck: (step, steps long, which tones, velocity). "*" is all of them.
STRUM = {
    "åttondel": ((0, 4, "*", 82), (4, 4, "*", 72), (8, 4, "*", 78), (12, 4, "*", 72)), "fjärdedel": ((0, 3, "*", 82), (4, 3, "*", 74), (8, 3, "*", 80), (12, 3, "*", 74)),
    "driv": tuple((step, 2, "5", 92 if step % 8 == 0 else 78) for step in range(0, 16, 2)),
    "brutet": tuple((step, 4, index, 66 if step else 76) for step, index in zip(range(0, 16, 2), (0, 1, 2, 3, 2, 1, 2, 1))),
    "arpeggio": tuple((step, 1, index, 70 if step % 4 else 80) for step, index in zip(range(16), (0, 1, 2, 3, 2, 1, 2, 3, 0, 1, 2, 3, 2, 1, 2, 3))),
    "utanför": ((2, 2, "*", 84), (6, 2, "*", 84), (10, 2, "*", 84), (14, 2, "*", 84)), "gles": ((0, 6, "*", 70), (6, 8, "*", 62)),
    "stick": ((2, 1, "*", 74), (4, 1, "*", 82), (7, 1, "*", 66), (10, 1, "*", 74), (12, 1, "*", 82), (15, 1, "*", 62)),
    "bakslag": ((2, 1, "*", 78), (6, 1, "*", 84), (10, 1, "*", 78), (14, 1, "*", 84)), "växel": ((4, 2, "*", 78), (6, 2, "*", 58), (12, 2, "*", 78), (14, 2, "*", 58)),
    "synkop": ((0, 3, "*", 74), (3, 3, "*", 70), (6, 2, "*", 66), (10, 3, "*", 72), (13, 3, "*", 68)), "vals": ((4, 3, "*", 74), (8, 3, "*", 70)),
    "lång": ((0, 16, "*", 62),),
}


def comping(made, chords, hands, steps, soft=0):
    """The chords as they are played: [(step, long, pitch, velocity), ...]."""
    out = []
    for at, (item, tones) in enumerate(zip(chords, voiced(chords))):
        high = tones + [tone + 12 for tone in tones]
        root = 40 + (item.root - 40) % 12
        power = [root, root + 7, root + 12]
        for step, long, which, force in STRUM[hands]:
            if step >= steps:
                continue
            long = min(long, steps - step)
            picked = tones if which == "*" else power if which == "5" else [high[which]]
            out += [(at * steps + step, long, pitch, force - soft) for pitch in picked]
    return out


def bass_line(made, chords, walk, steps, kicks, rng, full=False):
    """The bass: on the chord's root when it begins, and on its way to the next before it ends."""
    out = []
    low = 33 if GM.get(made.bass) != 32 else 31
    for at, item in enumerate(chords):
        root = low + (item.root - low) % 12
        fifth = root + 7 if 7 in KINDS[item.kind] and root + 7 <= 52 else root + 6 if 6 in KINDS[item.kind] else root - 5 if root - 5 >= 28 else root
        ahead = chords[(at + 1) % len(chords)]
        next_ = low + (ahead.root - low) % 12
        if walk == "lång":
            notes = [(0, steps, root, 84)]
        elif walk == "åttondel":
            notes = [(step, 2, root, 92 if step % 8 == 0 else 80) for step in range(0, steps, 2)]
        elif walk == "oktav":
            notes = [(step, 2, root + 12 * (step // 2 % 2), 90 if step % 4 == 0 else 78) for step in range(0, steps, 2)]
        elif walk == "mellan":
            notes = [(step, 2, root, 92) for step in range(2, steps, 4)]
        elif walk == "växel":
            notes = [(0, 6, root, 92), (steps // 2, 6, fifth, 84)]
        elif walk == "gående":
            third = root + KINDS[item.kind][1]
            lead = next_ + rng.choice((-1, 1)) if next_ != root else fifth
            line = [root, third, fifth, lead] if rng.random() < .6 else [root, fifth, third, lead]
            notes = [(step, 4, pitch, 88 if step % 8 == 0 else 80) for step, pitch in zip(range(0, steps, 4), line)]
        elif walk == "gles":
            notes = [(0, 6, root, 94), (7, 3, root, 76), (10, 5, fifth if at % 2 else root, 84)]
        else:  # With the kick.
            strikes = sorted({0, *(step for step in kicks if step < steps)})
            notes = [(step, min(6, (strikes[index + 1] if index + 1 < len(strikes) else steps) - step), root, 94 if step == 0 else 84) for index, step in enumerate(strikes)]
            if next_ != root and steps == 16:
                way = [pitch for pitch in range(min(root, next_), max(root, next_) + 1) if pitch % 12 in made.key.scale and pitch not in (root, next_)]
                notes = [item_ for item_ in notes if item_[0] < 14] + [(14, 2, min(way, key=lambda pitch: abs(pitch - next_)) if way else root, 78)]
        if full and walk == "följ" and steps == 16 and rng.random() < .35:
            notes.append((6, 2, root + 12, 72))
        out += [(at * steps + step, min(long, steps - step), pitch, force + rng.randint(-4, 4)) for step, long, pitch, force in notes if step < steps]
    return out


# ---------------------------------------------------------------------- playing the whole song
# Part -> (drums, bass, pad, melody): how much of each. The second verse and the last chorus have more.
WEIGHT = {"intro": (1, 0, 1, 0), "vers": (2, 1, 0, 1), "stick": (2, 1, 1, 1), "refräng": (3, 2, 1, 1), "brygga": (1, 1, 1, 1), "solo": (3, 2, 1, 1), "slut": (2, 1, 1, 0)}


def compose(made):
    """The song of a plan, in tracks."""
    way, steps = made.way, made.way.beats * 4
    feel = groove.feel(made.beat or way.beat or "pop")
    played = {name: [] for name in ("lead", "second", "comp", "pad", "bass", "drums")}
    marks, at, counts, lines = [], 0, {}, {}
    last_chorus = max((index for index, name in enumerate(made.order) if name == "refräng"), default=-1)

    def put(track, notes, begin, slack=.94):
        for step, long, pitch, force in notes:
            start = fall(begin + step, feel)
            played[track].append((round(start * STEP), round((start + max(.5, (fall(begin + step + long, feel) - start) * slack)) * STEP), pitch, force))

    for index, name in enumerate(made.order):
        bars = made.bars(name)
        base = made.chords[name]
        chords = [base[bar % len(base)] for bar in range(bars)]
        if name == "slut":  # Home, and there it stays.
            home = Chord(made.key.root, "m" if made.key.minor else "")
            chords = [*(base[bar % len(base)] for bar in range(bars - 1)), home]
        counts[name] = counts.get(name, 0) + 1
        drums, bass, pad, sung = WEIGHT[name]
        total = made.order.count(name)
        marks.append((at * steps * STEP, T(NAMES[name]) + (f" {counts[name]}" if total > 1 else "")))
        following = made.order[index + 1] if index + 1 < len(made.order) else ""
        begin = at * steps
        again = counts[name] > 1 or index == last_chorus
        own = random.Random(f"{made.seed} {name}")  # The same part is played alike each time: a song is known by it.

        # Drums first: the bass goes with them.
        kicks = [step for step, drum, _force in groove.bar(made.beat or "pop", min(3, max(2, drums)), steps, 0) if drum == groove.KICK]
        if made.beat:
            for bar in range(bars):
                ending = bar == bars - 1
                fill = 0
                if ending and following and name != "intro":
                    fill = (8 if following in ("refräng", "solo") else 4) if steps == 16 else 4
                    fill = 4 if made.beat in groove.SOFT else fill
                elif bar % 8 == 7 and not ending:
                    fill = 4
                level = drums
                if name == "intro" and bar < bars // 2 and len(made.order) > 3:
                    level = 0
                if name == "slut" and ending:
                    continue
                opening = bar == 0 and name in ("refräng", "solo") and index > 0
                for step, drum, force in groove.bar(made.beat, level, steps, bar, fill if level > 1 or ending else 0, opening, (), own):
                    played["drums"].append((round(fall(begin + bar * steps + step, feel) * STEP), round((fall(begin + bar * steps + step, feel) + .5) * STEP), drum, force))

        hands = way.hands
        if made.comp:
            if name in ("intro", "brygga") and hands in ("driv", "stick", "utanför"):
                hands = "lång"
            put("comp", comping(made, chords[:-1] if name == "slut" else chords, hands, steps, 0 if name in ("refräng", "solo") else 8), begin, .98 if hands in ("lång", "brutet") else .9)
        if made.pad and (pad or again):
            put("pad", [(bar * steps, steps, pitch, 58) for bar, tones in enumerate(voiced(chords[:-1] if name == "slut" else chords, 55, 74)) for pitch in tones], begin, .99)
        if made.bass and bass:
            put("bass", bass_line(made, chords[:-1] if name == "slut" else chords, way.walk, steps, kicks, own, bass > 1), begin)
        if made.melody and sung:
            if name not in lines:
                lines[name] = melody(made, name, chords, own, busy=.8 if name == "solo" else None)
            line = lines[name]
            put("lead", line, begin)
            if index == last_chorus and made.order.count("refräng") > 1:
                put("second", second(line, made.key, chords, steps), begin)
        elif made.melody and name == "intro" and made.hooks.get("refräng") is not None and bars >= 4 and len(made.order) > 3:
            rhythm = [(step * 4, 4) for step in range(len(made.hooks["refräng"]))]  # The line to remember, once, slowly and softly.
            tonic = 60 + made.key.root if made.key.root <= 7 else 48 + made.key.root
            half = bars // 2
            put("lead", [(half * steps + step, long, near(steps_from(made.key, tonic, pitch), scale(made.key, chords[half + step // steps]) if step % 8 else
                          chords[half + step // steps].tones), 66) for (step, long), pitch in zip(rhythm, made.hooks["refräng"]) if step < half * steps], begin)
        if name == "slut":  # The last chord, by everyone.
            bar = (begin + (bars - 1) * steps) * STEP
            end = bar + steps * STEP
            tones = voiced(chords)[-1]
            for track, pitches, force in (("comp", tones if made.comp else (), 84), ("pad", tones if made.pad else (), 60),
                                          ("bass", (33 + (made.key.root - 33) % 12,) if made.bass else (), 92), ("lead", (near(67, {made.key.root}),) if made.melody else (), 84)):
                played[track] += [(bar, end, pitch, force) for pitch in pitches]
            if made.beat:
                played["drums"] += [(bar, bar + STEP, groove.KICK, 108), (bar, bar + STEP, groove.CRASH, 104)]
        at += bars
    return song(made, played, marks)


def song(made, played, marks):
    """The tracks, named as the person would name them, with General MIDI's sounds as a beginning."""
    comment = T("Gjord i KLART OS på den egna datorn") + (f" · {made.by}" if made.by else "")
    out = midi.Song(TICKS, [midi.head(made.tempo, made.way.beats, made.way.unit, T(made.way.name), comment, marks, (made.key.sharps, made.key.minor))])
    channel = 0
    for name, title, instrument, volume, pan in (
            ("lead", "Melodi", made.lead, 104, 64), ("second", "Melodi 2", made.lead, 78, 78), ("comp", "Ackord", made.comp, 84, 50),
            ("pad", "Matta", made.pad, 66, 84), ("bass", "Bas", made.bass, 100, 64), ("drums", "Trummor", "", 104, 64)):
        if not played[name]:
            continue
        if name == "drums":
            out.tracks.append(midi.part(T(title), midi.DRUMS, played[name], 0, volume, pan))
            continue
        # Plain names: how å, ä and ö are written in a MIDI file was never settled, and each program guesses.
        out.tracks.append(midi.part(T(title), channel, played[name], GM[instrument], volume, pan))
        channel += 1
    if len(out.tracks) == 1:
        raise Trouble(T("Det blev inget kvar att spela. Ta bort något av det som ska vara utan."))
    return out
