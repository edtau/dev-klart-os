from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import json
import re
import struct
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import model  # noqa: E402
import palette  # noqa: E402
import wallpapers  # noqa: E402

DESKTOP = ROOT / "desktop"


def webp_size(path):
    """Width and height out of a WebP header, lossy (VP8) or lossless (VP8L)."""
    data = path.read_bytes()[:30]
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError(path)
    if data[12:16] == b"VP8 ":
        return tuple(v & 0x3FFF for v in struct.unpack("<HH", data[26:30]))
    bits = struct.unpack("<I", data[21:25])[0]
    return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1


class Remembered(TestCase):
    """A picture of your own is read for its colours once, not twice by every program that starts."""

    def test_the_colours_come_back_only_for_the_same_picture(self):
        with tempfile.TemporaryDirectory() as tmp:
            file, key = Path(tmp) / "klart/farger.json", ("/home/klart/sjö.jpg", 17)
            colours = ("#8fa3b0", "#0b1a26", "#f4efe2")
            self.assertIsNone(wallpapers.remembered(file, key))
            wallpapers.remember(file, key, colours)
            self.assertEqual(wallpapers.remembered(file, key), colours)
            self.assertIsNone(wallpapers.remembered(file, (key[0], 18)), "the file has been replaced")
            self.assertIsNone(wallpapers.remembered(file, ("/home/klart/annan.jpg", 17)))
            wallpapers.remember(file, ("/home/klart/annan.jpg", 3), colours)
            self.assertIsNone(wallpapers.remembered(file, key), "only the latest picture is kept")

    def test_a_broken_file_only_means_reading_the_picture(self):
        with tempfile.TemporaryDirectory() as tmp:
            file, key = Path(tmp) / "farger.json", ("/a.jpg", 1)
            right = {"picture": ["/a.jpg", 1], "colours": ["#000000", "#111111", "#222222"]}
            for bad in ("", "[]", "null", "{", json.dumps({**right, "colours": ["#000000"]}), json.dumps({**right, "colours": 3}),
                        json.dumps({**right, "colours": ["red; } * {", "#111111", "#222222"]})):
                file.write_text(bad)
                self.assertIsNone(wallpapers.remembered(file, key), bad)
            file.write_text(json.dumps(right))
            self.assertEqual(wallpapers.remembered(file, key), ("#000000", "#111111", "#222222"))
            wallpapers.remember(Path("/proc/finns/inte.json"), key, right["colours"])  # Nothing to write: no error.


class Packs(TestCase):
    """The packs that follow the day: a place for every colour theme, in four lights."""

    def test_every_colour_theme_has_a_pack_of_its_own(self):
        # In the themes' order, so the cards and the list of themes read alike.
        self.assertEqual(tuple(theme for _key, _name, theme in wallpapers.PACKS), palette.PALETTES)
        self.assertEqual(len({key for key, _name, _theme in wallpapers.PACKS}), len(palette.PALETTES))
        self.assertEqual(wallpapers.pack_for("skog"), "skog")
        self.assertEqual(wallpapers.pack_for("ett tema som inte finns"), "sjo")
        english = json.loads((DESKTOP / "en.json").read_text(encoding="utf-8"))
        self.assertEqual([name for _key, name, _theme in wallpapers.PACKS if name not in english], [])

    def test_four_sharp_pictures_and_a_small_card_each(self):
        expected = {"farger.json"}
        for key, _name, _theme in wallpapers.PACKS:
            self.assertEqual(webp_size(wallpapers.card(DESKTOP, key)), (192, 108))
            expected.add(f"{key}.webp")
            for phase in wallpapers.PHASES:
                path = wallpapers.picture(DESKTOP, key, "", phase)
                self.assertEqual(webp_size(path), (2560, 1440), path)
                expected.add(path.name)
        found = {path.name: path.stat().st_size for path in (DESKTOP / "bakgrunder").iterdir()}
        self.assertEqual(set(found), expected)
        # They come with every update of the desktop: small, one by one and together.
        self.assertLess(max(found.values()), 250 * 1024)
        self.assertLess(sum(found.values()), 6 * 2**20)

    def test_the_picture_follows_the_choice_the_theme_and_the_clock(self):
        name = lambda *args: getattr(wallpapers.picture(DESKTOP, *args), "name", None)  # noqa: E731
        self.assertEqual(name("dyner", "skog", "kvall"), "dyner-kvall.webp")
        self.assertEqual(name("tema", "skog", "kvall"), "skog-kvall.webp")
        self.assertEqual(name("tema", "", "natt"), "sjo-natt.webp")
        self.assertIsNone(name("", "skog", "dag"))
        with tempfile.TemporaryDirectory() as empty:  # Files missing: Gryning, never a crash.
            self.assertIsNone(wallpapers.picture(empty, "tema", "", "dag"))
            self.assertIsNone(wallpapers.colours(Path(empty) / "bakgrunder/sjo-dag.webp"))

    def test_the_choice_is_a_preference_like_the_others(self):
        self.assertEqual((model.DEFAULTS["pack"], model.DEFAULTS["phase"]), ("", "dag"))  # Gryning stays the first picture.
        for value in ("", "tema", "sjo", "koppar"):
            self.assertTrue(model.valid("pack", value))
        for value in ("../sjo", "Sjö", None):
            self.assertFalse(model.valid("pack", value))
        self.assertFalse(model.valid("phase", "lunch"))

    def test_the_colours_are_known_without_opening_the_pictures(self):
        light = {}
        for key, _name, _theme in wallpapers.PACKS:
            for phase in wallpapers.PHASES:
                average, dark, bright = wallpapers.colours(wallpapers.picture(DESKTOP, key, "", phase))
                self.assertLess(palette.luminance(dark), palette.luminance(bright))
                light[key, phase] = palette.luminance(average)
            # The day is seen in every place: night is by far the darkest, day no darker than evening.
            self.assertLess(light[key, "natt"], .5 * min(light[key, p] for p in ("gryning", "dag", "kvall")), key)
            self.assertGreaterEqual(light[key, "dag"], light[key, "kvall"], key)
            self.assertLess(light[key, "natt"], .06, key)
        self.assertIsNone(wallpapers.colours(DESKTOP / "natt.jpg"))

    def test_the_places_keep_what_their_themes_promise(self):
        """docs/FARGTEMAN.md: Kvällsvila has almost no blue and is dark all day, Dämpat and Fokus
        have almost no colour."""
        def average(key, phase):
            return palette._rgb(wallpapers.colours(wallpapers.picture(DESKTOP, key, "", phase))[0])
        for phase in wallpapers.PHASES:
            r, _g, b = average("glod", phase)
            self.assertLess(b, .6 * r, phase)
            self.assertLess(max(average("glod", phase)), 110)
            self.assertLess(max(average("horisont", phase)) - min(average("horisont", phase)), 8, phase)
            self.assertLess(max(average("vass", phase)) - min(average("vass", phase)), 34, phase)

    def test_the_lake_at_night_rests_the_eyes(self):
        """docs/DESIGN.md, Mörkt läge: dim and with little blue, for KLART's own dark windows."""
        average, _dark, bright = wallpapers.colours(wallpapers.picture(DESKTOP, "sjo", "", "natt"))
        r, _g, b = palette._rgb(average)
        self.assertLess(b - r, 24)
        self.assertLess(palette.luminance(average), .025)
        self.assertLess(palette.luminance(bright), .06)

    def test_the_script_draws_exactly_these(self):
        script = (ROOT / "scripts/make-wallpaper-packs").read_text(encoding="utf-8")
        drawn = re.findall(r'^    "(\w+)": \(\w+, \{$', script[script.index("\nPACKS = {"):], re.M)
        self.assertEqual(sorted(drawn), sorted(key for key, _name, _theme in wallpapers.PACKS))
        self.assertIn(f"PHASES = {json.dumps(wallpapers.PHASES).replace('[', '(').replace(']', ')')}", script)


class Wallpapers(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "hem"
        self.here = Path(self.tmp.name) / "klart"
        (self.home / "Bilder").mkdir(parents=True)
        self.here.mkdir()
        for _, name in wallpapers.BUILTIN:
            (self.here / name).write_bytes(b"inbyggd")
        self.env = {}

    def tearDown(self):
        self.tmp.cleanup()

    def adopt(self, path, check=lambda p: None):
        return wallpapers.adopt(path, self.home, self.here, check, self.env)

    def test_ships_four_wallpapers(self):
        self.assertEqual([t for t, _ in wallpapers.builtin(ROOT / "desktop")], ["Gryning", "Kväll", "Natt", "Fjäll"])
        for _, path in wallpapers.builtin(ROOT / "desktop"):
            self.assertLess(path.stat().st_size, 3 * 2**20, path)

    def test_a_pick_is_copied_and_survives_the_original(self):
        photo = self.home / "Bilder/Semester Åre.JPEG"
        photo.write_bytes(b"jpeg-data")
        kept = self.adopt(photo)
        self.assertEqual(kept.parent, self.home / ".local/share/klart/bakgrund")
        self.assertTrue(kept.name.startswith("bakgrund-") and kept.suffix == ".jpg")
        self.assertEqual(kept.stat().st_mode & 0o777, 0o644)
        photo.unlink()
        self.assertEqual(kept.read_bytes(), b"jpeg-data")
        self.assertTrue(wallpapers.kept(kept, self.home, self.here, self.env))

    def test_same_picture_is_one_copy_and_tidy_keeps_only_the_current(self):
        a, b = self.home / "a.png", self.home / "b.webp"
        a.write_bytes(b"A")
        b.write_bytes(b"B")
        first, again = self.adopt(a), self.adopt(a)
        self.assertEqual(first, again)
        second = self.adopt(b)
        wallpapers.tidy(self.home, second, self.env)
        self.assertEqual(list(second.parent.iterdir()), [second])
        wallpapers.tidy(self.home, None, self.env)
        self.assertEqual(list(second.parent.iterdir()), [])

    def test_builtin_and_existing_copies_are_used_where_they_are(self):
        natt = self.here / "natt.jpg"
        self.assertEqual(self.adopt(natt), natt)
        self.assertFalse(wallpapers.folder(self.home, self.env).exists())

    def test_refusals_leave_nothing_behind(self):
        for name, text in (("dokument.pdf", "PNG, JPEG eller WebP"), ("borta.png", "finns inte")):
            if name.endswith(".pdf"):
                (self.home / name).write_bytes(b"x")
            with self.assertRaisesRegex(ValueError, text):
                self.adopt(self.home / name)
        big = self.home / "stor.png"
        big.write_bytes(b"x" * 11)
        with patch.object(wallpapers, "LIMIT", 10), self.assertRaisesRegex(ValueError, "64 MB"):
            self.adopt(big)
        broken = self.home / "trasig.png"
        broken.write_bytes(b"inte en bild")
        def check(path):
            raise ValueError("Bilden kunde inte läsas")
        with self.assertRaisesRegex(ValueError, "kunde inte läsas"):
            self.adopt(broken, check)
        folder = wallpapers.folder(self.home, self.env)
        self.assertEqual(list(folder.iterdir()) if folder.exists() else [], [])

    def test_data_folder_follows_xdg(self):
        self.assertEqual(wallpapers.folder(Path("/h"), {"XDG_DATA_HOME": "/d"}), Path("/d/klart/bakgrund"))
        self.assertEqual(wallpapers.folder(Path("/h"), {"XDG_DATA_HOME": "rel"}), Path("/h/.local/share/klart/bakgrund"))

    def test_usable(self):
        (self.home / "x.WEBP").write_bytes(b"x")
        self.assertTrue(wallpapers.usable(self.home / "x.WEBP"))
        self.assertFalse(wallpapers.usable(self.home / "Bilder"))
        self.assertFalse(wallpapers.usable(self.home / "saknas.png"))
