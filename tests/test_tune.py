"""Songs in notes: a whole one from a description, and drums to one the person has (desktop/tune.py and what it
uses). Every song is written, read back and looked at as another music program would."""
from collections import Counter
import io
import json
import os
from pathlib import Path
import random
import runpy
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import ai  # noqa: E402
import compose  # noqa: E402
import create  # noqa: E402
import drummer  # noqa: E402
import groove  # noqa: E402
import lang  # noqa: E402
import midi  # noqa: E402
import midisound  # noqa: E402
import tune  # noqa: E402

FORM = {"style": "rock", "key": "E minor", "tempo": 140, "verse_chords": ["Em", "C", "G", "D"], "chorus_chords": ["C", "D", "Em", "Em"],
        "bridge_chords": ["Am", "Am", "B7", "B7"], "verse_melody": [1, 1, 2, 3, 2, 1], "chorus_melody": [5, 5, 6, 8, 7, 5],
        "order": ["intro", "verse", "chorus", "verse", "chorus", "bridge", "chorus", "outro"]}


def file(*tracks, form=1, division=480):
    """A MIDI file by hand, byte for byte."""
    return b"MThd" + struct.pack(">IHHH", 6, form, len(tracks), division) + b"".join(
        b"MTrk" + struct.pack(">I", len(track)) + track for track in tracks)


def played(notes, channel=0, program=0, division=480, facts=(), name="Piano"):
    """Someone's song: notes as (beat, beats long, pitch)."""
    track = midi.part(name, channel, [(round(at * division), round((at + long) * division), pitch, 90) for at, long, pitch in notes], program)
    return midi.Song(division, [[(0, body) for body in facts], track])


def again(song):
    return midi.parse(midi.pack(song))


def drums_of(song):
    return [note for note in midi.notes(song) if note.channel == midi.DRUMS]


class Files(unittest.TestCase):
    def test_lengths_as_midi_writes_them(self):
        for value, raw in ((0, b"\0"), (0x7F, b"\x7f"), (0x80, b"\x81\0"), (0x3FFF, b"\xff\x7f"), (0x0FFFFFFF, b"\xff\xff\xff\x7f")):
            self.assertEqual(midi.length(value), raw)
            self.assertEqual(midi.number(raw, 0), (value, len(raw)))

    def test_running_status_and_a_stroke_of_nothing_is_a_note_that_ends(self):
        song = midi.parse(file(b"\0\x90\x3c\x40\x60\x3c\0\0\x40\x40\x60\x40\0\0\xff\x2f\0", division=96))
        self.assertEqual([(note.start, note.end, note.pitch) for note in midi.notes(song)], [(0, 96, 60), (96, 192, 64)])

    def test_everything_in_one_track_becomes_a_track_each(self):
        one = b"\0\xff\x51\x03\x07\xa1\x20\0\x90\x3c\x40\0\x91\x30\x40\x60\x80\x3c\0\0\x81\x30\0\0\xff\x2f\0"
        song = midi.parse(file(one, form=0, division=96))
        self.assertEqual([len({note.channel for note in midi.notes(song) if note.track == track}) for track in range(3)], [0, 1, 1])
        self.assertEqual(midi.pack(song)[8:10], b"\0\1")  # Format 1: GarageBand does not take the other.

    def test_what_klart_does_not_know_goes_along_untouched(self):
        odd = b"\0\xf0\x05\x7e\x7f\x09\x01\xf7\0\xff\x7f\x03abc\0\xe0\x12\x34\0\x90\x3c\x40\x60\x80\x3c\x11\0\xff\x2f\0"
        song = midi.parse(file(b"\0\xff\x2f\0", odd))
        self.assertEqual(again(song).tracks, song.tracks)
        self.assertIn((0, b"\xf0\x05\x7e\x7f\x09\x01\xf7"), song.tracks[1])

    def test_broken_files_are_told_of_and_never_a_crash(self):
        whole = midi.pack(compose.compose(compose.plan("pop", seed=1)))
        for raw in (b"", b"MThd", b"ID3" + b"\0" * 90, whole[:20], file(b"\0\xff\x2f\0"), file(b"\x00\x90\x3c"), whole[:12] + b"\xe7\x28" + whole[14:]):
            with self.assertRaises(midi.Trouble):
                midi.parse(raw)
        chance = random.Random(5)
        for _ in range(300):
            raw = bytearray(whole[:3000])
            for _ in range(8):
                raw[chance.randrange(len(raw))] = chance.randrange(256)
            try:
                drummer.add(midi.parse(bytes(raw)))
            except midi.Trouble:
                pass

    def test_a_file_cut_short_gives_what_there_is(self):
        whole = midi.pack(compose.compose(compose.plan("pop", seed=1)))
        self.assertTrue(midi.notes(midi.parse(whole[:2000])))

    def test_bars_follow_the_time_and_an_upbeat_is_a_short_one(self):
        sign = [(0, midi.said(0x58, bytes((1, 2, 24, 8)))), (480, midi.said(0x58, bytes((3, 2, 24, 8)))), (480 * 7, midi.said(0x58, bytes((6, 3, 36, 8))))]
        bars = midi.bars(midi.Song(480, [sign]), 480 * 10)
        self.assertEqual([(bar.start // 480, bar.length // 480, bar.steps) for bar in bars], [(0, 1, 4), (1, 3, 12), (4, 3, 12), (7, 3, 12)])

    def test_time_through_a_change_of_tempo(self):
        tempo = [(0, midi.said(0x51, (500_000).to_bytes(3, "big"))), (960, midi.said(0x51, (1_000_000).to_bytes(3, "big")))]
        song = midi.Song(480, [tempo, midi.part("x", 0, [(0, 1920, 60, 90)])])
        self.assertAlmostEqual(midi.seconds(song), 3.0)
        self.assertEqual(midi.clock(160.4), "2:40")


class Songs(unittest.TestCase):
    def test_every_way_of_playing_gives_a_whole_song(self):
        for style in compose.STYLES:
            for seed in range(3):
                made = compose.plan("", {**FORM, "style": style, "key": "", "tempo": 0, "verse_chords": [], "chorus_chords": []} if seed else {"style": style}, seed=seed)
                self.assertEqual(made.style, style)
                song = again(compose.compose(made))
                notes, steps = midi.notes(song), made.way.beats * 4
                self.assertTrue(75 < midi.seconds(song) < 240, (style, midi.seconds(song)))
                self.assertTrue(all(0 <= note.pitch < 128 and note.end > note.start for note in notes))
                lead = [note for note in notes if note.channel == 0]
                self.assertTrue(all(48 <= note.pitch <= 90 for note in lead), (style, seed, min(n.pitch for n in lead), max(n.pitch for n in lead)))
                # A voice sings one tone at a time, and no more than one song in the same track.
                self.assertTrue(all(one.end <= two.start for one, two in zip(lead, lead[1:])), (style, seed))
                chords = [made.chords[name][bar % len(made.chords[name])] for name in made.order for bar in range(made.bars(name))]
                chords[-1] = chords[-1] if made.order[-1] != "slut" else compose.Chord(made.key.root, "m" if made.key.minor else "")
                first = [note for note in lead if note.start % (steps * 120) == 0]
                right = sum(note.pitch % 12 in chords[note.start // (steps * 120)].tones for note in first)
                self.assertGreater(right, .9 * len(first), (style, seed))
                bass = [note for note in notes if note.start % (steps * 120) == 0 and note.pitch < 50 and note.channel != midi.DRUMS]
                if made.bass and made.way.walk not in ("mellan",):
                    low = {note.start: note.pitch for note in reversed(bass)}
                    self.assertTrue(all(pitch % 12 == chords[at // (steps * 120)].root for at, pitch in low.items()), style)

    def test_a_song_ends_on_its_first_note_with_everyone(self):
        made = compose.plan("rocklåt", FORM, seed=2)
        song = again(compose.compose(made))
        last = max(note.start for note in midi.notes(song) if note.channel != midi.DRUMS)
        ending = [note for note in midi.notes(song) if note.start == last]
        self.assertEqual({note.pitch % 12 for note in ending if note.channel != midi.DRUMS}, {4, 7, 11})  # E minor.
        self.assertIn(groove.CRASH, {note.pitch for note in ending if note.channel == midi.DRUMS})

    def test_the_chorus_is_the_same_each_time_and_higher_than_the_verse(self):
        made = compose.plan("poplåt", FORM, seed=7)
        song, at, heard = again(compose.compose(made)), 0, {}
        for name in made.order:
            end = at + made.bars(name) * 1920
            heard.setdefault(name, []).append([(note.start - at, note.pitch) for note in midi.notes(song) if note.channel == 0 and at <= note.start < end])
            at = end
        self.assertEqual(heard["refräng"][0], heard["refräng"][1])
        self.assertEqual(heard["vers"][0], heard["vers"][1])

        def middle(line):
            return sum(pitch for _at, pitch in line) / len(line)
        self.assertGreater(middle(heard["refräng"][0]), middle(heard["vers"][0]))

    def test_the_persons_words_go_before_the_model(self):
        made = compose.plan("en glad reggae i C-dur, 74 bpm, med trumpet och orgel", FORM, seed=1)
        self.assertEqual((made.style, made.tempo, made.key.said(), made.lead, made.comp), ("reggae", 74, "C-dur", "trumpet", "orgel"))
        made = compose.plan("något att köra bil till", FORM, seed=1)
        self.assertEqual((made.style, made.tempo, made.key.said()), ("rock", 140, "E-moll"))
        self.assertEqual([compose.chord(name, made.key) for name in FORM["verse_chords"]], made.chords["vers"])
        self.assertEqual(made.hooks["refräng"], FORM["chorus_melody"])
        self.assertEqual(made.order, ["intro", "vers", "refräng", "vers", "refräng", "brygga", "refräng", "slut"])

    def test_what_should_not_be_there_is_not(self):
        song = compose.compose(compose.plan("rocklåt utan trummor", seed=1))
        self.assertFalse(drums_of(song))
        made = compose.plan("poplåt utan bas och trummor, utan melodi", seed=1)
        self.assertEqual((made.bass, made.beat, made.melody), ("", "", False))
        made = compose.plan("lugn pianomusik", seed=1)
        song = again(compose.compose(made))
        self.assertEqual({body[1] for track in song.tracks for _tick, body in track if body[0] >> 4 == 0xC}, {0})
        self.assertLess(made.tempo, 90)
        self.assertEqual(compose.plan("elgitarr", seed=1).comp, "elgitarr")
        with self.assertRaises(midi.Trouble):
            compose.compose(compose.plan("utan trummor, utan bas, utan melodi, utan ackord", {"style": "jazz"}, seed=1))

    def test_as_long_as_was_asked_for(self):
        for seconds in (30, 60, 120, 180, 300, 480):
            for style in ("pop", "punk", "ballad", "vals", "blues"):
                made = compose.plan(style, FORM, seconds, seed=3)
                long = midi.seconds(again(compose.compose(made)))
                self.assertLess(abs(long - seconds), max(20, seconds * .2), (style, seconds, long, made.order))

    def test_whatever_the_model_answers_it_is_a_song(self):
        odd = [{}, [], "nej", {"style": "opera"}, {"key": 7, "tempo": "snabbt", "order": "intro verse"}, {"verse_chords": ["X", None, 4, "Hm7b13"]},
               {"verse_melody": ["a", 99, -99, 1e99, None, 3]}, {"order": ["chorus"] * 90}, {"order": ["outro", "intro"]}, {"tempo": -4},
               {"verse_chords": "Am F C G", "chorus_chords": ["VI", "VII", "i", "i"], "key": "a-moll"}, {"verse_chords": ["C"] * 400}]
        for said in odd:
            made = compose.plan("en låt", compose.answer(json.dumps(said)) if not isinstance(said, str) else compose.answer(said), seed=4)
            self.assertTrue(midi.notes(again(compose.compose(made))), said)
        self.assertEqual(compose.answer('Visst! ```json\n{"tempo": 90}\n```'), {"tempo": 90})
        self.assertEqual(compose.answer('{"tempo": 9'), {})

    def test_keys_and_chords_as_people_and_models_write_them(self):
        for text, root, minor in (("A minor", 9, True), ("Am", 9, True), ("a-moll", 9, True), ("C-dur", 0, False), ("F# major", 6, False), ("Bb", 10, False), ("H-moll", 11, True),
                                  ("Ess-dur", 3, False), ("Fiss-moll", 6, True)):
            self.assertEqual(compose.key_of(text), compose.Key(root, minor), text)
        self.assertIsNone(compose.key_of("snabb"))
        c, am = compose.Key(0, False), compose.Key(9, True)
        for text, key, root, kind in (("F#m7", c, 6, "m7"), ("C/E", c, 0, ""), ("Hm", c, 11, "m"), ("vi", c, 9, "m"), ("bVII", c, 10, ""), ("V7", c, 7, "7"),
                                      ("VII", am, 7, ""), ("bVII", am, 7, ""), ("iio7", am, 11, "m7b5"), ("Dsus4", c, 2, "sus4"), ("Bbmaj7", c, 10, "maj7")):
            self.assertEqual(compose.chord(text, key), compose.Chord(root, kind), text)
        self.assertEqual([compose.Key(root, False).sharps for root in (0, 7, 2, 5, 10, 11)], [0, 1, 2, -1, -2, 5])
        self.assertEqual((compose.Key(9, True).sharps, compose.Key(4, True).sharps, compose.Key(2, True).sharps), (0, 1, -1))

    def test_a_key_that_does_not_go_with_its_chords_gives_way(self):
        made = compose.plan("en låt", {**FORM, "key": "C# major"}, seed=1)
        self.assertEqual(made.key.scale and set(made.key.scale), set(compose.Key(4, True).scale))

    def test_swedish_words_for_how_it_should_be(self):
        for text, style in (("glad poplåt om sommaren", "pop"), ("lugn vaggvisa", "vaggvisa"), ("visa med gitarr", "visa"), ("Amiga-musik till ett spel", "chip"),
                            ("episk filmmusik", "film"), ("åttiotalssynt", "synt"), ("sorglig ballad", "ballad"), ("svensk dansbandslåt", "dansband"), ("lofi att plugga till", "hiphop"),
                            ("visar vägen", ""), ("popcorn", "pop")):
            self.assertEqual(compose.named(text), style, text)
        self.assertTrue(compose.plan("sorglig låt", seed=1).key.minor)
        self.assertFalse(compose.plan("glad låt", seed=1).key.minor)


class Drums(unittest.TestCase):
    def song(self, text="pop", seed=1, **_kw):
        return again(compose.compose(compose.plan(text + " utan trummor", seed=seed)))

    def test_nothing_of_the_persons_song_is_changed(self):
        song = self.song()
        whole, alone, _way = drummer.add(song, seed=1)
        whole = again(whole)
        self.assertEqual(whole.tracks[:-1], song.tracks)
        self.assertEqual({note.channel for note in midi.notes(whole) if note.track == len(whole.tracks) - 1}, {midi.DRUMS})
        alone = again(alone)
        self.assertEqual({note.channel for note in midi.notes(alone)}, {midi.DRUMS})
        self.assertEqual(midi.bpm(alone), midi.bpm(song))
        self.assertEqual([(note.start, note.pitch) for note in drums_of(alone)], [(note.start, note.pitch) for note in drums_of(whole)])

    def test_the_backbeat_is_where_it_should_be_whatever_the_file_counts_in(self):
        for division in (96, 120, 480, 960):
            line = [(beat / 2, .5, 60 + beat % 3) for beat in range(8 * 32)]
            song = again(played(line, division=division))
            snares = Counter((note.start / division) % 4 for note in drums_of(drummer.add(song, "pop", seed=1)[0]) if note.pitch == groove.SNARE and note.velocity > 80)
            self.assertEqual({place for place, count in snares.items() if count > 12}, {1.0, 3.0}, division)

    def test_waltz_and_six_eight_get_their_own(self):
        for sign, strong, way in (((3, 2, 24, 8), {1.0, 2.0}, "Vals"), ((6, 3, 36, 8), {1.5}, "6/8")):
            line = [(beat / 2, .5, 60 + beat % 5) for beat in range(6 * 32)]
            whole, _alone, said = drummer.add(again(played(line, facts=(midi.said(0x58, bytes(sign)),))), seed=1)
            snares = Counter((note.start / 480) % 3 for note in drums_of(whole) if note.pitch in (groove.SNARE, groove.RIM) and note.velocity > 60)
            self.assertEqual({place for place, count in snares.items() if count > 12}, strong)
            self.assertEqual(said, way)

    def test_a_song_that_swings_gets_drums_that_do(self):
        line = [(beat + part, .3, 60 + beat % 7) for beat in range(96) for part in (0, 2 / 3)]
        heard = drummer.listen(again(played(line)))
        self.assertTrue(heard.swung and not heard.loose)
        for note in drums_of(drummer.add(again(played(line)), seed=1)[0]):
            self.assertIn(round(note.start / 480 % 1, 2), (0, .33, .67, .83))
        self.assertFalse(drummer.listen(self.song()).swung)

    def test_the_kick_goes_with_the_bass(self):
        line = [(bar * 4 + at, .5, 36) for bar in range(16) for at in (0, 1.5, 2.5)] + [(beat / 2, .4, 72) for beat in range(128)]
        kicks = Counter(note.start / 480 % 4 for note in drums_of(drummer.add(again(played(line)), "pop", seed=1)[0]) if note.pitch == groove.KICK)
        self.assertTrue(min(kicks[0], kicks[1.5], kicks[2.5]) >= 11, kicks)

    def test_quiet_parts_get_less_and_silence_nothing(self):
        line = [(bar * 4, 4, 60) for bar in range(8)] + [(32 + beat / 4, .25, 48 + beat % 9) for beat in range(16 * 8)] + [(80 + beat / 4, .25, 50) for beat in range(16 * 4)]
        struck = Counter(note.start // 1920 for note in drums_of(drummer.add(again(played(line)), seed=1)[0]))
        self.assertLess(max(struck[bar] for bar in range(7)), min(struck[bar] for bar in range(8, 15)))
        self.assertFalse(any(struck[bar] for bar in range(16, 20)))

    def test_words_say_how(self):
        heard = drummer.listen(self.song())
        self.assertEqual(drummer.chosen("jazziga trummor", heard)[0], "jazz")
        self.assertEqual(drummer.chosen("hårdare", heard), ("pop", 1))
        self.assertEqual(drummer.chosen("lugna och enkla", heard), ("pop", -1))
        self.assertEqual(drummer.chosen("som ett åskväder", heard, {"beat": "metal", "power": 3}), ("metal", 1))
        self.assertEqual(drummer.chosen("som ett åskväder", heard, {"beat": "regn"}), ("pop", 0))
        soft, hard = (sum(note.velocity for note in drums_of(drummer.add(self.song(), text, seed=1)[0])) for text in ("lugna", "hårda"))
        self.assertLess(soft, hard)

    def test_old_drums_are_exchanged_and_it_is_said(self):
        old = again(compose.compose(compose.plan("pop", seed=1)))
        self.assertTrue(drummer.listen(old).drums)
        whole = again(drummer.add(old, "reggae", seed=1)[0])
        self.assertEqual(len({note.track for note in drums_of(whole)}), 1)
        self.assertEqual(len(whole.tracks), len(old.tracks))
        with self.assertRaises(midi.Trouble):
            drummer.listen(midi.Song(480, [midi.part("Trummor", midi.DRUMS, [(0, 60, 36, 90)])]))

    def test_a_song_played_freely_is_noticed(self):
        chance = random.Random(3)
        loose = [(beat * .731 + chance.random() * .2, .4, 60 + beat % 5) for beat in range(200)]
        self.assertTrue(drummer.listen(again(played(loose))).loose)
        self.assertFalse(drummer.listen(self.song("jazz")).loose)

    def test_no_drum_outside_the_song(self):
        for text in ("pop", "vals", "ballad", "punk", "jazz"):
            song = self.song(text, 5)
            whole, _alone, _way = drummer.add(song, seed=2)
            last = max(note.end for note in midi.notes(song))
            self.assertTrue(all(0 <= note.start < last for note in drums_of(whole)))

    def test_every_row_is_a_bar_long(self):
        for name, (feel, _follows, *kinds) in groove.BEATS.items():
            self.assertIn(feel, ("rak", "triol", "släpig"))
            self.assertIn(name, drummer.WAYS)
            for bars in kinds:
                for rows in bars:
                    self.assertEqual({len(row) for row in rows.values()}, {16}, name)
                    self.assertFalse(set("".join(rows.values())) - set("xXog."), name)
        for level in (THREE for kinds in (groove.THREE, groove.SIX) for THREE in kinds):
            self.assertEqual({len(row) for rows in level for row in rows.values()}, {12})
        for steps in (6, 8, 12, 14, 16, 18, 20, 24, 28):
            for beat in groove.BEATS:
                self.assertTrue(all(0 <= step < steps for step, _drum, _force in groove.bar(beat, 3, steps, 1, 4, True)))


class Home(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        env = {"HOME": folder.name, **{f"XDG_{name}_HOME": str(self.home / name.lower()) for name in ("DATA", "STATE", "CONFIG", "CACHE")}}
        patcher = patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_from_words_to_a_file_in_musik(self):
        asked = []

        def think(messages, form):
            asked.append((messages, form))
            return json.dumps(FORM)
        made = tune.write("glad låt om sommaren som midi, 2 minuter", think, "Provmodellen", seed=1)
        self.assertEqual(made.path, self.home / "Musik/Gjort med AI/Glad låt om sommaren.mid")
        self.assertEqual(asked[0][0][-1]["content"], "glad låt om sommaren")
        self.assertEqual(asked[0][1]["properties"]["style"]["enum"], list(compose.STYLES))
        self.assertTrue(made.about.startswith("Rock · E-moll · 140 BPM · "), made.about)
        self.assertEqual((made.notes, made.by), ([], "Provmodellen"))
        self.assertTrue(midi.notes(midi.read(made.path)))
        self.assertEqual([path.name for path in made.path.parent.iterdir()], [made.path.name])  # Nothing half written left.
        self.assertEqual(tune.write("glad låt om sommaren", seed=2).path.name, "Glad låt om sommaren 2.mid")

    def test_without_a_model_it_is_made_anyway_and_said(self):
        self.assertIn("utan språkmodell", tune.write("poplåt", seed=1).notes[0])
        self.assertIn("valde själv", tune.write("poplåt", lambda *_: "jag vet inte", "Liten", seed=1).notes[0])
        self.assertIsNone(tune.write("poplåt", cancelled=lambda: True))
        self.assertEqual(len(list((self.home / "Musik/Gjort med AI").iterdir())), 2)

    def test_drums_to_a_file_beside_it(self):
        mine = self.home / "Min låt.MID"
        mine.write_bytes(midi.pack(compose.compose(compose.plan("pop utan trummor", seed=1))))
        before = mine.read_bytes()
        made = tune.drums(mine, seed=1)
        self.assertEqual((made.path.name, made.alone.name), ("Min låt med trummor.mid", "Min låt bara trummor.mid"))
        self.assertEqual((mine.read_bytes(), made.notes), (before, []))
        asked = []
        tune.drums(mine, "jazz", lambda *args: asked.append(args) or "", seed=1)
        self.assertEqual(asked, [])  # KLART knows the word: no model is woken.
        tune.drums(mine, "som ett tåg", lambda *args: asked.append(args) or '{"beat": "country", "power": 2}', "Liten", seed=1)
        self.assertEqual(len(asked), 1)
        with self.assertRaises(midi.Trouble):
            tune.drums(self.home / "finns inte.mid")

    def test_the_word_midi_chooses_notes_and_is_not_in_the_name(self):
        for text, rest in (("en glad låt som midi", "en glad låt"), ("MIDI-låt med piano", "med piano"), ("rock i midiformat", "rock"), ("midi", "")):
            self.assertTrue(tune.asks(text), text)
            self.assertEqual(tune.without_word(text), rest)
        self.assertFalse(tune.asks("en låt om midjan"))
        self.assertNotIn("midi", create.KINDS)  # Nothing to fetch, so nothing in the store.

    def test_klart_ai_in_the_terminal(self):
        command = runpy.run_path(str(ROOT / "packaging/klart-ai"))
        said = []
        with patch.object(ai, "start", side_effect=ai.Unavailable("nej")), patch("sys.stderr", io.StringIO()):
            self.assertEqual(command["main"](["skapa", "midi", "glad", "poplåt"], said.append), 0)
            self.assertEqual(command["main"](["skapa", "trummor", said[0], "hårda"], said.append), 0)
            self.assertEqual(command["main"](["skapa", "trummor", "/finns/inte.mid"], said.append), 1)
        self.assertEqual([Path(path).name for path in said], ["Glad poplåt.mid", "Glad poplåt med trummor.mid", "Glad poplåt bara trummor.mid"])


class Model(unittest.TestCase):
    def test_ollama_is_held_to_the_form(self):
        sent = []

        def opener(request, timeout):
            sent.append(json.loads(request.data))
            return io.BytesIO(json.dumps({"message": {"content": "{}"}, "done": True}).encode() + b"\n")
        client = ai.Ollama(opener=opener)
        client.chat("m", compose.messages("en låt"), form=compose.form())
        client.chat("m", compose.messages("en låt"))
        self.assertEqual(sent[0]["format"], json.loads(json.dumps(compose.form())))
        self.assertNotIn("format", sent[1])


class Sound(unittest.TestCase):
    def test_it_is_heard_as_long_as_it_says_and_never_clipped_flat(self):
        made = compose.plan("poplåt", seed=1, seconds=20)
        out = io.BytesIO()
        song = again(compose.compose(made))
        midisound.write(song, out, 8000)
        out.seek(0)
        with wave.open(out) as heard:
            self.assertEqual((heard.getnchannels(), heard.getsampwidth(), heard.getframerate()), (2, 2, 8000))
            self.assertAlmostEqual(heard.getnframes() / 8000, midi.seconds(song) + 2, delta=1.1)
            raw = heard.readframes(heard.getnframes())
        values = struct.unpack(f"<{len(raw) // 2}h", raw)
        self.assertEqual(len(values), heard.getnframes() * 2)
        self.assertGreater(max(values), 6000)
        self.assertLess(sum(abs(value) >= 32767 for value in values), len(values) / 2000)

    def test_every_general_midi_sound_has_an_instrument(self):
        self.assertTrue(all(midisound.family(program) in midisound.SOUNDS for program in range(128)))
        player = midisound.Player(8000)
        self.assertTrue(all(player.drum(drum) for drum in range(27, 88)))

    def test_a_player_that_is_closed_ends_it(self):
        class Gone:
            stdin = type("Pipe", (), {"write": lambda *_: (_ for _ in ()).throw(BrokenPipeError())})()

            def wait(self):
                return 0
        with tempfile.TemporaryDirectory() as folder, patch.object(midisound.subprocess, "Popen", return_value=Gone()) as started:
            path = Path(folder) / "Låt.mid"
            path.write_bytes(midi.pack(compose.compose(compose.plan("pop", seed=1))))
            self.assertEqual(midisound.play(path), 0)
            self.assertIn("--force-media-title=Låt", started.call_args[0][0])


class English(unittest.TestCase):
    def test_a_song_in_english(self):
        self.addCleanup(lang.use, "sv")
        lang.use("en")
        made = compose.plan("sad song with cello", {"style": "ballad", "key": "Bb minor"}, seed=1)
        self.assertEqual((made.said(), made.lead or made.comp), ("Ballad · B flat minor", "cello"))
        names = [body[3:].decode() for track in compose.compose(made).tracks for _tick, body in track if body[:2] == b"\xff\x03"]
        self.assertIn("Drums", names)


if __name__ == "__main__":
    unittest.main()
