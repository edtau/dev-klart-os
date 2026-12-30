"""Inställningar → Ljud: volume and microphone through wpctl, never above 100 %."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import sound  # noqa: E402


def answer(stdout="", code=0, calls=None):
    def run(command, **_kw):
        if calls is not None:
            calls.append(command)
        return subprocess.CompletedProcess(command, code, stdout, "")
    return run


class Sound(unittest.TestCase):
    def test_wpctl_lines(self):
        self.assertEqual(sound.parse("Volume: 0.45"), (45, False))
        self.assertEqual(sound.parse("Volume: 0.30 [MUTED]"), (30, True))
        self.assertEqual(sound.parse("Volume: 1.50"), (100, False))  # Never above 100 % on the slider.
        self.assertIsNone(sound.parse("Translate ID or name to ID failed"))
        self.assertIsNone(sound.parse(""))

    def test_reading_without_pipewire_means_no_slider(self):
        self.assertEqual(sound.read(sound.SINK, answer("Volume: 0.62\n")), (62, False))
        self.assertIsNone(sound.read(sound.SINK, answer("", 1)))

        def missing(command, **_kw):
            raise FileNotFoundError(command[0])

        def slow(command, **_kw):
            raise subprocess.TimeoutExpired(command, 2)
        self.assertIsNone(sound.read(sound.SOURCE, missing))
        self.assertIsNone(sound.read(sound.SOURCE, slow))
        self.assertFalse(sound.set_mute(sound.SINK, True, missing))

    def test_setting_stays_within_0_and_100(self):
        calls = []
        self.assertTrue(sound.set_volume(sound.SINK, 140, answer(calls=calls)))
        sound.set_volume(sound.SOURCE, -5, answer(calls=calls))
        sound.set_mute(sound.SINK, True, answer(calls=calls))
        sound.set_mute(sound.SINK, False, answer(calls=calls))
        self.assertEqual(calls, [["wpctl", "set-volume", "-l", "1.0", sound.SINK, "1.00"],
                                 ["wpctl", "set-volume", "-l", "1.0", sound.SOURCE, "0.00"],
                                 ["wpctl", "set-mute", sound.SINK, "1"], ["wpctl", "set-mute", sound.SINK, "0"]])
        # The same step as the volume keys.
        self.assertIn("5%+", (ROOT / "desktop/wayfire.py").read_text())
        self.assertEqual(sound.STEP, 5)

    def test_ljud_shows_the_sliders_first_and_the_tool_for_details(self):
        settings = (ROOT / "desktop/settingspage.py").read_text()
        ljud = settings[settings.index("def build_sound(self):"):settings.index("def build_network(self):")]
        self.assertLess(ljud.index("self.sound_levels()"), ljud.index('self.app_row("In- och utgångar per program", "pavucontrol")'))
        self.assertIn("GLib.timeout_add(120, self.apply_level, device)", settings)  # A drag: a few calls.
        self.assertIn('"sound.py"', (ROOT / "scripts/desktop-deb").read_text())


if __name__ == "__main__":
    unittest.main()
