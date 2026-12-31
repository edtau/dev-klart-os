"""A laptop left on its battery goes to sleep (desktop/forgotten.py)."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import battery  # noqa: E402
import forgotten  # noqa: E402
import sound  # noqa: E402


class Night:
    """The minutes, wound by hand."""

    def __init__(self, calm=lambda: True):
        self.slept, self.minutes, self.timers = [], 0, []
        self.left = forgotten.Forgotten(calm, lambda: self.slept.append(self.minutes),
                                        lambda wait, call: self.timers.append((wait, call)))

    def pass_(self, minutes):
        for _ in range(minutes):
            self.minutes += 1
            timers, self.timers = self.timers, []
            for wait, call in timers:
                assert wait == 1
                call()


class Rules(unittest.TestCase):
    def test_ten_quiet_minutes_and_not_before(self):
        night = Night()
        night.left.dark(True)
        night.pass_(forgotten.QUIET - 1)
        self.assertEqual(night.slept, [])
        night.pass_(1)
        self.assertEqual(night.slept, [10])

    def test_work_starts_the_count_again(self):
        night = Night(lambda: night.minutes != 7)
        night.left.dark(True)
        night.pass_(16)
        self.assertEqual(night.slept, [])
        night.pass_(1)
        self.assertEqual(night.slept, [17])

    def test_someone_comes_back(self):
        night = Night()
        night.left.dark(True)
        night.pass_(9)
        night.left.dark(False)
        night.pass_(30)
        self.assertEqual((night.slept, night.timers), ([], []))
        night.left.dark(True)  # And leaves again: from the beginning.
        night.pass_(9)
        self.assertEqual(night.slept, [])

    def test_dark_twice_in_a_row_has_one_clock(self):
        night = Night()
        night.left.dark(True)
        night.left.dark(True)
        night.pass_(10)
        self.assertEqual(night.slept, [10])

    def test_a_sleep_that_was_held_back_is_tried_again(self):
        night = Night()
        night.left.dark(True)
        night.pass_(25)
        self.assertEqual(night.slept, [10, 20])


class Work(unittest.TestCase):
    def setUp(self):
        place = tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.proc = Path(place.name)
        (self.proc / "net").mkdir()
        self.time = self.busy = self.moved = 0
        self.power, self.sound = battery.Battery(60, False), False
        self.work = forgotten.Work(4, self.proc, lambda: self.power, lambda: self.sound)
        self.minute()
        self.work.calm()

    def minute(self, cores=0.0, moved=0, waited=0):
        """A minute in a computer with four cores, at a hundred ticks a second."""
        self.time += 24000
        self.busy += int(cores * 6000)
        self.moved += moved
        user, system = self.busy // 2, self.busy - self.busy // 2
        (self.proc / "stat").write_text(f"cpu  {user} 0 {system} {self.time - self.busy - waited} {waited} 0 0 0 0 0\ncpu0 1 2\n")
        (self.proc / "net/dev").write_text(
            "Inter-|   Receive\n face |bytes packets\n"
            f"    lo: {10 ** 9 * self.time} 0 0 0 0 0 0 0 {10 ** 9} 0 0 0 0 0 0 0\n"
            f"wlp3s0: {self.moved} 0 0 0 0 0 0 0 500 0 0 0 0 0 0 0\n")

    def test_nothing_goes_on(self):
        self.minute(cores=.05, moved=40_000)
        self.assertTrue(self.work.calm())

    def test_a_film_is_rendered_a_file_fetched_and_music_played(self):
        self.minute(cores=1)
        self.assertFalse(self.work.calm())
        self.minute(moved=20_000_000)
        self.assertFalse(self.work.calm())
        self.sound = True
        self.minute()
        self.assertFalse(self.work.calm())
        self.sound = False
        self.minute()
        self.assertTrue(self.work.calm())

    def test_never_with_the_charger_in(self):
        self.power = battery.Battery(60, True)
        self.minute()
        self.assertFalse(self.work.calm())
        self.power = battery.Battery(60, False)  # Pulled out: only that minute counts, not those before.
        self.minute()
        self.assertTrue(self.work.calm())

    def test_waiting_for_a_disk_is_not_work(self):
        self.minute(waited=6000)
        self.assertTrue(self.work.calm())

    def test_the_first_look_has_nothing_to_compare_with(self):
        self.assertFalse(forgotten.Work(4, self.proc, lambda: self.power, lambda: False).calm())

    def test_this_computers_own_numbers_can_be_read(self):
        busy, passed = forgotten.worked()
        self.assertTrue(0 < busy < passed)
        self.assertGreaterEqual(forgotten.sent(), 0)


class Sound(unittest.TestCase):
    def test_only_what_is_heard_right_now(self):
        lines = " └─ Streams:\n        75. Firefox\n             63. output_FL       > ALC257:playback_FL\t[%s]\n"

        def says(text):
            return lambda *_a, **_k: subprocess.CompletedProcess([], 0, text, "")
        self.assertTrue(sound.playing(says(lines % "active")))
        self.assertFalse(sound.playing(says(lines % "paused")))
        self.assertFalse(sound.playing(says("")))

        def missing(*_a, **_k):
            raise FileNotFoundError
        self.assertFalse(sound.playing(missing))


if __name__ == "__main__":
    unittest.main()
