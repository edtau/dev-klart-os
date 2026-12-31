"""What the volume and light keys just changed (desktop/level.py)."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import lang  # noqa: E402
import level  # noqa: E402
import sound  # noqa: E402


class Levels(unittest.TestCase):
    def setUp(self):
        lang.use("sv")

    def test_volume_and_microphone(self):
        asked = []

        def heard(device, answer=(45, False)):
            asked.append(device)
            return answer
        self.assertEqual(level.read("volume", heard=heard), ("Volym", 45, "45 %"))
        self.assertEqual(level.read("mic", heard=heard), ("Mikrofon", 45, "45 %"))
        self.assertEqual(asked, [sound.SINK, sound.SOURCE])

    def test_off_is_said_in_words_and_the_bar_is_empty(self):
        self.assertEqual(level.read("volume", heard=lambda _d: (45, True)), ("Ljudet är av", 0, ""))
        self.assertEqual(level.read("mic", heard=lambda _d: (80, True)), ("Mikrofonen är av", 0, ""))

    def test_nothing_without_sound_or_a_screen_of_its_own(self):
        self.assertIsNone(level.read("volume", heard=lambda _d: None))
        self.assertIsNone(level.read("annat"))
        with tempfile.TemporaryDirectory() as empty:
            self.assertIsNone(level.read("light", Path(empty)))

    def test_the_screens_light(self):
        with tempfile.TemporaryDirectory() as place:
            broken, screen = (Path(place) / "class/backlight" / name for name in ("a", "intel_backlight"))
            for folder, now, most in ((broken, "0", "0"), (screen, "600", "1500")):
                folder.mkdir(parents=True)
                (folder / "brightness").write_text(now + "\n")
                (folder / "max_brightness").write_text(most + "\n")
            self.assertEqual(level.read("light", Path(place)), ("Ljusstyrka", 40, "40 %"))

    def test_every_word_fits_and_is_in_english(self):
        import re
        width = int(re.search(r"^NAME = (\d+)", (ROOT / "desktop/notice.py").read_text(), re.M)[1])
        for word in (*level.NAMES.values(), *level.OFF.values()):
            self.assertIn(word, lang.texts("en"))
            self.assertLessEqual(len(word), width + 4, word)


if __name__ == "__main__":
    unittest.main()
