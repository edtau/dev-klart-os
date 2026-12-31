"""The battery (desktop/battery.py): read from /sys, and a word only when it is running out."""
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import battery  # noqa: E402
import entries  # noqa: E402
import lang  # noqa: E402


class Computer:
    """A /sys with the power supplies a test needs."""

    def __init__(self, **supplies):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        for name, files in supplies.items():
            place = self.root / "class/power_supply" / name
            place.mkdir(parents=True)
            for file, value in files.items():
                (place / file).write_text(f"{value}\n")

    def __enter__(self):
        return self.root

    def __exit__(self, *_):
        self.folder.cleanup()


def pack(status="Discharging", now=30, full=50, rate=10, **more):
    million = 1000000
    return {"type": "Battery", "present": 1, "status": status, "energy_now": now * million,
            "energy_full": full * million, "power_now": rate * million, "capacity": round(100 * now / full), **more}


class Reading(unittest.TestCase):
    def setUp(self):
        lang.use("sv")

    def test_a_computer_without_one(self):
        with Computer(AC={"type": "Mains", "online": 1}) as sysfs:
            self.assertIsNone(battery.read(sysfs))
            self.assertEqual(entries.battery(sysfs), [])
        with tempfile.TemporaryDirectory() as empty:
            self.assertIsNone(battery.read(Path(empty)))

    def test_on_its_own_power(self):
        with Computer(BAT0=pack(), AC={"type": "Mains", "online": 0}) as sysfs:
            found = battery.read(sysfs)
        self.assertEqual((found.percent, found.mains, found.charging, found.hours), (60, False, False, 3))
        self.assertEqual(battery.line(found), "60 %, räcker ungefär 3 timmar")

    def test_charging_and_full(self):
        for status, line in (("Charging", "60 %, laddas"), ("Not charging", "60 %, laddaren är i"),
                             ("Full", "60 %, laddaren är i"), ("Unknown", "60 %, laddaren är i")):
            with Computer(BAT1=pack(status)) as sysfs:
                found = battery.read(sysfs)
            self.assertTrue(found.mains, status)
            self.assertEqual(battery.line(found), line)

    def test_the_mouse_is_not_the_computer(self):
        with Computer(hidpp_battery_0=pack(now=1, scope="Device")) as sysfs:
            self.assertIsNone(battery.read(sysfs))

    def test_two_batteries_as_in_a_thinkpad(self):
        # The small one is used first, the big one waits.
        with Computer(BAT0=pack("Unknown", 40, 40, 0), BAT1=pack("Discharging", 5, 20, 9)) as sysfs:
            found = battery.read(sysfs)
        self.assertEqual((found.percent, found.mains, found.hours), (75, False, 5))

    def test_counted_in_charge_with_a_negative_current(self):
        files = {"type": "Battery", "status": "Discharging", "charge_now": 2000000, "charge_full": 4000000,
                 "current_now": -1000000, "capacity": 50}
        with Computer(BAT0=files) as sysfs:
            found = battery.read(sysfs)
        self.assertEqual((found.percent, found.hours), (50, 2))

    def test_only_a_level(self):
        with Computer(BAT0={"type": "Battery", "status": "Discharging", "capacity": 41}) as sysfs:
            found = battery.read(sysfs)
        self.assertEqual((found.percent, found.hours, battery.line(found)), (41, None, "41 % kvar"))

    def test_nonsense_does_not_stop_the_desktop(self):
        with Computer(BAT0={"type": "Battery", "status": "", "capacity": "okänd", "energy_now": "", "energy_full": 0},
                      BAT1=pack(now=80, full=50), BAT2=pack(present=0)) as sysfs:
            self.assertEqual(battery.read(sysfs).percent, 100)

    def test_time_is_no_more_exact_than_it_is_known(self):
        for hours, words in ((0.02, "5 minuter"), (0.4, "25 minuter"), (0.93, "55 minuter"), (0.97, "en timme"), (1.2, "en timme"),
                             (1.3, "1,5 timmar"), (2.1, "2 timmar"), (2.6, "2,5 timmar"), (11.9, "12 timmar")):
            self.assertEqual(battery.left(hours), words, hours)


class World:
    """What Guard does, in order, with a battery and a clock that are set by hand."""

    def __init__(self, percent=80, mains=False):
        self.battery = battery.Battery(percent, mains)
        self.done, self.timers, self.seconds = [], [], 0
        self.guard = battery.Guard(lambda: self.battery, lambda heading, text, stay: self.done.append((heading, text, stay)),
                                   lambda: self.done.append("bort"), lambda: self.done.append("sov"),
                                   lambda wait, call: self.timers.append((self.seconds + wait, call)))

    def wait(self, seconds):
        end = self.seconds + seconds
        while self.timers and min(self.timers, key=lambda t: t[0])[0] <= end:
            timer = min(self.timers, key=lambda t: t[0])
            self.timers.remove(timer)
            self.seconds = timer[0]
            timer[1]()
        self.seconds = end

    def at(self, percent, mains=False, seconds=130):
        self.battery = battery.Battery(percent, mains)
        self.done.clear()
        self.wait(seconds)
        return [item if isinstance(item, str) else item[0] for item in self.done]


class Words(unittest.TestCase):
    def setUp(self):
        lang.use("sv")

    def test_nothing_until_it_is_low(self):
        world = World()
        for percent in (80, 50, 30, 16):
            self.assertEqual(world.at(percent), [], percent)
        self.assertEqual(world.at(16, mains=True), [])

    def test_each_word_once(self):
        world = World()
        self.assertEqual(world.at(15), ["Batteriet är snart slut"])
        self.assertEqual(world.done[0][2], battery.LINGER)
        for percent in (14, 16, 15, 6):  # It wavers. Said once is enough.
            self.assertEqual(world.at(percent), [], percent)
        self.assertEqual(world.at(5), ["Batteriet är nästan slut"])
        self.assertEqual(world.done[0][2], 0, "this one stays until the charger is in")
        self.assertIn("5 % kvar", world.done[0][1])
        self.assertEqual(world.at(4), [])

    def test_the_charger_takes_the_word_away_at_once(self):
        world = World()
        world.at(5)
        self.assertEqual(world.at(5, mains=True, seconds=battery.ALERT), ["bort"])
        self.assertEqual(world.at(20, mains=True), [])
        self.assertEqual(world.at(14), ["Batteriet är snart slut"], "and it is said again the next time")

    def test_asleep_before_it_is_empty_and_only_once(self):
        world = World()
        self.assertEqual(world.at(3, seconds=20), ["Datorn somnar om en minut"])
        self.assertEqual(world.at(3, seconds=battery.NOTICE), ["bort", "sov"])
        # Woken without a charger: a worn battery may stand at 0 for an hour.
        self.assertEqual(world.at(1, seconds=3600), [])

    def test_the_charger_in_the_last_minute(self):
        world = World()
        world.at(2, seconds=20)
        self.assertEqual(world.at(2, mains=True, seconds=3600), ["bort"])

    def test_the_levels_in_the_text_are_the_ones_used(self):
        self.assertTrue(battery.LOW > battery.NEARLY > battery.EMPTY > 0)
        world = World()
        world.at(5)
        self.assertEqual(re.findall(r"Vid (\d+) %", world.done[0][1]), [str(battery.EMPTY)])

    def test_english(self):
        lang.use("en")
        self.addCleanup(lang.use, "sv")
        world = World()
        self.assertEqual(world.at(15), ["The battery is running low"])
        self.assertEqual(battery.line(battery.Battery(64, False, hours=2.5)), "64 %, about 2.5 hours left")


class Found(unittest.TestCase):
    def test_in_sok_by_name_and_first(self):
        import search
        lang.use("sv")
        with Computer(BAT0=pack()) as sysfs:
            row = entries.battery(sysfs)
        engine = search.Search(entries.items((), "sv") + row, None, None, [], "/home/a")
        for typed in ("batteri", "batt", "laddning"):
            found = engine.find(typed)[0]
            self.assertEqual((found.title, found.note), ("Batteri", "60 %, räcker ungefär 3 timmar"), typed)


if __name__ == "__main__":
    unittest.main()
