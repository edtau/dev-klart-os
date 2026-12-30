"""Light by day, dark by night, and the reading light."""
from datetime import datetime, timedelta
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import daylight  # noqa: E402

M = runpy.run_path(str(ROOT / "desktop/model.py"))
K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))


def at(clock, day=20):
    h, m = map(int, clock.split(":"))
    return datetime(2026, 12, day, h, m)


def prefs(**changes):
    values = dict(M["DEFAULTS"])
    values.update(changes)
    return values


class Clock(unittest.TestCase):
    def test_day_and_night(self):
        for clock, dark in (("06:59", True), ("07:00", False), ("12:00", False), ("18:59", False),
                            ("19:00", True), ("23:59", True), ("00:00", True)):
            self.assertEqual(daylight.dark_at(at(clock), "07:00", "19:00"), dark, clock)

    def test_dark_part_of_the_day_and_equal_times(self):
        # Someone who sleeps by day: dark from 08 to 16.
        self.assertTrue(daylight.dark_at(at("12:00"), "16:00", "08:00"))
        self.assertFalse(daylight.dark_at(at("20:00"), "16:00", "08:00"))
        self.assertFalse(daylight.dark_at(at("20:00"), "07:00", "07:00"))

    def test_choice_wins_over_the_clock(self):
        self.assertTrue(daylight.wants_dark(prefs(), at("22:00")))
        self.assertFalse(daylight.wants_dark(prefs(appearance="light"), at("22:00")))
        self.assertTrue(daylight.wants_dark(prefs(appearance="dark"), at("12:00")))

    def test_the_next_change_is_the_first_minute_that_differs(self):
        # Looked up directly, not by trying every minute of the day: the same answer at any time.
        for light, dark in (("07:00", "19:00"), ("22:30", "05:00"), ("00:00", "23:30"), ("08:00", "08:30"), ("06:00", "06:00")):
            for start in range(0, 1440, 17):
                now = datetime(2026, 12, 20, start // 60, start % 60, 31)
                tried = [now.replace(second=0) + timedelta(minutes=n) for n in range(1, 1441)]
                here = daylight.phase(now, light, dark)
                first = next(t for t in tried if daylight.phase(t, light, dark) != here)
                self.assertEqual(daylight.next_phase(now, light, dark), (first, daylight.phase(first, light, dark)))
                flips = [t for t in tried if daylight.dark_at(t, light, dark) != daylight.dark_at(now, light, dark)]
                self.assertEqual(daylight.next_change(now, light, dark), flips[0] if flips else None)

    def test_next_change_and_what_the_page_says(self):
        self.assertEqual(daylight.next_change(at("12:10"), "07:00", "19:00"), at("19:00"))
        self.assertEqual(daylight.next_change(at("22:00"), "07:00", "19:00"), at("07:00", 21))
        self.assertIsNone(daylight.next_change(at("22:00"), "07:00", "07:00"))
        self.assertEqual(daylight.describe(prefs(), at("12:10")), "Blir mörkt klockan 19.00.")
        self.assertEqual(daylight.describe(prefs(), at("22:00")), "Blir ljust klockan 07.00 i morgon.")
        self.assertEqual(daylight.describe(prefs(appearance="dark"), at("22:00")), "")

    def test_the_wallpaper_follows_the_same_clock(self):
        for clock, phase in (("06:59", "natt"), ("07:00", "gryning"), ("08:59", "gryning"), ("09:00", "dag"),
                             ("16:59", "dag"), ("17:00", "kvall"), ("18:59", "kvall"), ("19:00", "natt"), ("00:00", "natt")):
            self.assertEqual(daylight.phase(at(clock), "07:00", "19:00"), phase, clock)
        # Night is exactly when windows are dark, whatever the times: one change, not two.
        for light, dark in (("07:00", "19:00"), ("16:00", "08:00"), ("05:30", "00:30"), ("07:00", "07:00"), ("10:00", "11:00")):
            for minute in range(0, 1440, 7):
                now = at(f"{minute // 60:02d}:{minute % 60:02d}")
                self.assertEqual(daylight.phase(now, light, dark) == "natt", daylight.dark_at(now, light, dark))
        # A short day still has a morning, a middle and an evening; a day without night goes round.
        self.assertEqual([daylight.phase(at(c), "10:00", "11:30") for c in ("10:00", "10:30", "11:00")], ["gryning", "dag", "kvall"])
        self.assertEqual([daylight.phase(at(c), "07:00", "07:00") for c in ("07:00", "23:00", "05:00")], ["gryning", "dag", "kvall"])

    def test_the_line_under_the_wallpapers(self):
        import lang
        self.assertEqual(daylight.next_phase(at("12:10"), "07:00", "19:00"), (at("17:00"), "kvall"))
        self.assertEqual(daylight.next_phase(at("22:00"), "07:00", "19:00"), (at("07:00", 21), "gryning"))
        self.assertEqual(daylight.describe_phase(prefs(), at("12:10")), "Nu dag, kväll från 17.00.")
        self.assertEqual(daylight.describe_phase(prefs(appearance="light"), at("18:00")), "Nu kväll, natt från 19.00.")
        try:
            lang.use("en")
            self.assertEqual(daylight.describe_phase(prefs(), at("12:10")), "Now day, evening from 17:00.")
        finally:
            lang.use("sv")

    def test_the_time_follows_the_language(self):
        """07.00 in Swedish, 07:00 in English, in the line and in the choices for Ljust från."""
        import lang
        try:
            lang.use("en")
            self.assertEqual(daylight.describe(prefs(), at("22:00")), "Turns light at 07:00 tomorrow.")
            self.assertEqual(lang.clock(19, 30), "19:30")
        finally:
            lang.use("sv")
        self.assertEqual(lang.clock(7, 0), "07.00")
        page = (ROOT / "desktop/settingspage.py").read_text()
        self.assertIn('lang.clock(h, m)) for h in range(24)', page)


class ReadingLight(unittest.TestCase):
    def test_commands(self):
        self.assertIsNone(daylight.reading_light(prefs(warm="off")))
        auto = daylight.reading_light(prefs())
        self.assertEqual(auto, ["wlsunset", "-t", "4000", "-T", "6500", "-S", "07:00", "-s", "19:00", "-d", "1800"])
        always = daylight.reading_light(prefs(warm="on", warm_k=3400))
        self.assertEqual(always[:5], ["wlsunset", "-t", "3400", "-T", "3401"])

    def test_settings_accept_only_sensible_values(self):
        valid = M["valid"]
        for key, good, bad in (("appearance", "dark", "blue"), ("warm", "on", "yes"), ("light_from", "06:30", "6:30"),
                               ("dark_from", "23:59", "24:00"), ("warm_k", 4500, 1000)):
            self.assertTrue(valid(key, good), key)
            self.assertFalse(valid(key, bad), key)


class Search(unittest.TestCase):
    def test_search_offers_light_dark_and_reading(self):
        commands = {tuple(c) for c in K["SETTINGS"].values()}
        for command in (("klart", "appearance", "dark"), ("klart", "appearance", "light"),
                        ("klart", "appearance", "auto"), ("klart", "warm", "toggle")):
            self.assertIn(command, commands)

    def test_running_desktop_gets_it_over_dbus(self):
        calls = []
        run = lambda cmd, **kw: (calls.append(cmd), type("R", (), {"returncode": 0})())[1]
        self.assertEqual(K["set_look"]("appearance", "dark", {}, run), 0)
        self.assertEqual(calls[0][-6:], ["sava{sv}", "appearance", "1", "s", "dark", "0"])
        K["set_look"]("warm", "toggle", {"warm": "on"}, run)
        self.assertEqual(calls[1][-2], "auto")
        K["set_look"]("warm", "toggle", {"warm": "auto"}, run)
        self.assertEqual(calls[2][-2], "on")
        self.assertEqual(K["set_look"]("warm", "blue", {}, run), 2)

    def test_without_desktop_it_is_stored(self):
        import tempfile
        run = lambda cmd, **kw: type("R", (), {"returncode": 1})()
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {"XDG_CONFIG_HOME": tmp}):
            sys.path.insert(0, str(ROOT / "desktop"))
            K["set_look"]("appearance", "dark", {}, run)
            stored = (Path(tmp) / "klart/preferences.json").read_text()
        self.assertIn('"appearance": "dark"', stored)


if __name__ == "__main__":
    unittest.main()
