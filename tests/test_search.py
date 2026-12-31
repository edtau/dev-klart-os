"""Sök: what stands first for what is typed, how fast, and what it remembers. No GTK."""
from pathlib import Path
import json
import runpy
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "desktop"), str(ROOT / "tests")]
import catalog  # noqa: E402
import entries  # noqa: E402
import findex  # noqa: E402
import lang  # noqa: E402
import search  # noqa: E402
import search_truth as truth  # noqa: E402
from windows import titled  # noqa: E402

APPS = [(app_id, name[0], "", "", "") for app_id, name in catalog.NAMES.items()]


def engine(paths, home="/home/e", memory=None, apps=APPS, ages=None):
    """A search among KLART's list and these paths in home. ages: days since each was changed."""
    now = 1767100000
    times = [now - 86400 * age for age in ages or [100] * len(paths)]
    files = search.Files(([f"{home}/{path}" for path in paths], times), home, now)
    return search.Search(entries.items(apps), files, memory)


def titles(found):
    return [item.title for item in found]


class Truth(unittest.TestCase):
    """The answer key (search_truth.py): what a person types, and what they mean."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.home = Path(cls.tmp.name)
        truth.build(cls.home)
        cls.index = cls.home / ".cache/index"
        findex.write(cls.index, findex.scan([cls.home])[0])
        files = search.load_files(cls.index, cls.home)
        cls.search = search.Search(entries.items(APPS), files)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def first(self, asked):
        wrong = []
        for text, wanted in asked:
            found = self.search.find(text)
            top = found[0] if found else None
            if top is None or not truth.right((top.title, top.path and top.path[len(str(self.home)) + 1:]), wanted):
                wrong.append((text, top and top.title))
        return wrong

    def test_the_right_answer_stands_first(self):
        # fuzzel, which KLART had before, has 76 of these 105 first (tests/fuzzel_truth.py).
        self.assertLessEqual(len(self.first(truth.TUNED)), 1, self.first(truth.TUNED))
        self.assertLessEqual(len(self.first(truth.HELD)), 3, self.first(truth.HELD))

    def test_letter_by_letter_gives_the_same_as_all_at_once(self):
        for text in ("budget 2027", "kapitel 12", "nara readme", "bugdet"):
            for n in range(1, len(text) + 1):
                stepwise = self.search.find(text[:n])
            fresh = search.Search(self.search.items, self.search.files).find(text)
            self.assertEqual([item.key for item in stepwise], [item.key for item in fresh], text)

    def test_nine_thousand_names_answer_between_two_letters(self):
        times = []
        for text, _wanted in truth.TUNED:
            self.search.last = None
            start = time.perf_counter()
            self.search.find(text)
            times.append(time.perf_counter() - start)
        times.sort()
        self.assertLess(times[len(times) // 2], .05)  # 1 ms on a computer of today; a CI machine may be busy.


class Order(unittest.TestCase):
    def test_dots_order_and_slips(self):
        found = engine(["Dokument/Årsredovisning.pdf", "Dokument/Ekonomi/Budget 2027.ods"])
        for text in ("årsr", "arsr", "ÅRSR", "redovisning"):
            self.assertEqual(titles(found.find(text))[0], "Årsredovisning.pdf", text)
        for text in ("2027 budget", "ekonomi budget", "bugdet", "budgt", "bbudget", "bidget"):
            self.assertEqual(titles(found.find(text))[0], "Budget 2027.ods", text)
        self.assertEqual(found.find("budget 2026"), [])  # A year is never a slip.

    def test_dots_that_were_typed_count(self):
        found = engine(["Dokument/Manus/", "Anteckningar/Arbete/Möten/Möte måndag.md"])
        self.assertEqual(titles(found.find("mån"))[0], "Möte måndag")
        self.assertEqual(titles(found.find("man"))[0], "Manus")
        self.assertEqual(titles(found.find("lås"))[0], "Lås")

    def test_names_from_a_mac(self):
        """macOS writes å as a and a ring of its own."""
        found = engine(["Bilder/Fa\u030aro\u0308.jpg"])
        self.assertEqual(len(found.find("fårö")), 1)
        self.assertEqual(len(found.find("faro")), 1)

    def test_a_program_comes_before_a_file_and_a_document_before_code(self):
        found = engine(["Projekt/a/term.dart", "Projekt/a/budget.dart", "Dokument/Ekonomi/2027/budget.ods"])
        self.assertEqual(titles(found.find("term"))[:2], ["Terminal", "term.dart"])
        self.assertEqual(titles(found.find("budget"))[:2], ["budget.ods", "budget.dart"])

    def test_newer_comes_first_among_equals_and_then_the_natural_order(self):
        found = engine(["Dokument/Rapport ett.odt", "Dokument/Rapport två.odt"], ages=[300, 1])
        self.assertEqual(titles(found.find("rapport"))[0], "Rapport två.odt")
        found = engine([f"Dokument/Kapitel {n}.odt" for n in range(1, 13)])
        self.assertEqual(titles(found.find("kapitel 1"))[0], "Kapitel 1.odt")
        self.assertEqual(titles(found.find("kapitel 12"))[0], "Kapitel 12.odt")

    def test_folders_are_found_and_open_in_utforskaren(self):
        found = engine(["Dokument/Manus/", "Dokument/Manus/Kapitel 1.odt"])
        top = found.find("manus")[0]
        self.assertEqual((top.title, top.note, top.command),
                         ("Manus", "mapp  ·  Dokument", ("klart", "files", "/home/e/Dokument/Manus")))

    def test_the_same_name_in_many_folders_does_not_fill_the_answer(self):
        found = engine([f"Projekt/{n}/README.md" for n in range(20)] + ["Dokument/Readmore/Lista readme.txt"])
        names = titles(found.find("readme"))
        self.assertEqual(names[:4], ["README.md"] * 3 + ["Lista readme.txt"])
        self.assertEqual(len(names), 21)  # The others come after.

    def test_what_each_row_opens(self):
        found = engine(["Spel/Turrican.adf", "Anteckningar/Bok/Allmänt/Inköp.md", "a b;$(x).txt"])
        self.assertEqual(found.find("turrican")[0].command, ("klart-spela", "/home/e/Spel/Turrican.adf"))
        page = found.find("inköp")[0]
        self.assertEqual((page.title, page.note, page.command),
                         ("Inköp", "anteckning i Bok", ("klart", "notes", "/home/e/Anteckningar/Bok/Allmänt/Inköp.md")))
        self.assertEqual(len([item for item in found.find("inköp") if "Inköp" in item.title]), 1)  # Once, not as a file too.
        odd = found.find("a b")[0]
        self.assertEqual((odd.note, odd.command), ("hem", ("xdg-open", "/home/e/a b;$(x).txt")))  # Never a shell.
        self.assertEqual(found.find("firefox")[0].command, ("program", "firefox-esr.desktop"))

    def test_odd_input(self):
        found = engine(["Dokument/a.txt"])
        for text in ("", " ", "_", "...", "\\", "*", "[", "(", "a" * 500, "\u030a", "🙂", "a\tb"):
            self.assertIsInstance(found.find(text), list, repr(text))
        self.assertEqual(search.Search([], None).find("a"), [])

    def test_an_empty_search_starts_with_klart(self):
        self.assertEqual(titles(engine([]).find(""))[:3], ["Utforskaren", "Terminal", "Anteckningar"])


class OpenWindows(unittest.TestCase):
    """What is already open is gone to, not opened again."""

    def find(self, text, names, paths=("Dokument/Ekonomi/Budget 2027.ods", "Dokument/Budget 2026.ods"), memory=None):
        opened = [search.window_item(n, *titled(name), n + 1) for n, name in enumerate(names)]
        base = engine(list(paths))
        return search.Search(base.items, base.files, memory, opened).find(text)

    def test_the_name_of_a_window_is_what_it_shows_and_the_program(self):
        for name, parts in (("Budget 2027.ods — LibreOffice Calc", ("Budget 2027.ods", "LibreOffice Calc")),
                            ("main.dart - nara - VSCodium", ("main.dart - nara", "VSCodium")),
                            ("e@klart: ~  ·  Terminal", ("e@klart: ~", "Terminal")),
                            ("Wi-Fi", ("Wi-Fi", "")), ("  ", ("", "")), (None, ("", "")), (" - x", ("- x", ""))):
            self.assertEqual(titled(name), parts, name)

    def test_an_open_file_is_one_row_that_goes_to_its_window(self):
        found = self.find("bud", ["Nyheter — Mozilla Firefox", "Budget 2027.ods — LibreOffice Calc"])
        self.assertEqual([(item.title, item.note, item.command) for item in found[:2]],
                         [("Budget 2027.ods", "öppen  ·  Super + 2", ("window", "1")),
                          ("Budget 2026.ods", "Dokument", ("xdg-open", "/home/e/Dokument/Budget 2026.ods"))])
        self.assertEqual(found[0].path, "/home/e/Dokument/Ekonomi/Budget 2027.ods")  # Ctrl + Enter: its folder.
        self.assertEqual(len([item for item in found if "2027" in item.title]), 1)
        # Found by its folder too, where the window's title says nothing.
        self.assertEqual(self.find("ekonomi", ["Budget 2027.ods — LibreOffice Calc"])[0].command, ("window", "0"))

    def test_the_same_name_in_two_folders_is_never_guessed(self):
        paths = ("Projekt/nara/main.dart", "Projekt/weather/main.dart")
        found = self.find("main", ["main.dart - VSCodium"], paths)
        self.assertEqual([(item.title, item.command[0]) for item in found[:3]],
                         [("main.dart", "window"), ("main.dart", "xdg-open"), ("main.dart", "xdg-open")])
        found = self.find("main", ["main.dart - weather - VSCodium"], paths)
        self.assertEqual({item.path: item.command[0] for item in found},
                         {"/home/e/Projekt/weather/main.dart": "window", "/home/e/Projekt/nara/main.dart": "xdg-open"})

    def test_a_longer_name_is_not_taken_for_a_shorter(self):
        found = self.find("rapport", ["Min rapport.odt — LibreOffice Writer"], ("a/rapport.odt", "a/Min rapport.odt"))
        self.assertEqual({item.title: item.command[0] for item in found}, {"Min rapport.odt": "window", "rapport.odt": "xdg-open"})

    def test_a_programs_name_starts_the_program(self):
        found = self.find("firefox", ["Nyheter — Mozilla Firefox"])
        self.assertEqual(found[0].command, ("program", "firefox-esr.desktop"))
        self.assertIn(("window", "0"), [item.command for item in found[:3]])  # And its window is close by.

    def test_an_empty_search_does_not_list_windows(self):
        self.assertNotIn("window", [item.command[0] for item in self.find("", ["Nyheter — Mozilla Firefox"])])


class Words(unittest.TestCase):
    def test_other_words_belong_to_something_that_is_listed(self):
        named = {label.split(entries.SEP)[0] for table in (entries.CORE, entries.SETTINGS, entries.TOUCHPAD, entries.SESSION) for label in table}
        self.assertEqual([key for key in entries.ALSO if key not in named and key not in catalog.NAMES], [])

    def test_found_in_both_languages_whatever_klart_speaks(self):
        lang.use("en")
        try:
            found = search.Search(entries.items(APPS, "en"))
            self.assertEqual(found.find("inställningar")[0].title, "Settings")
            self.assertEqual(found.find("settings")[0].title, "Settings")
        finally:
            lang.use("sv")
        self.assertEqual(engine([]).find("settings")[0].title, "Inställningar")

    def test_each_thing_is_listed_once(self):
        listed = [(item.title, item.note) for item in entries.items(APPS)]
        self.assertEqual(sorted(listed), sorted(set(listed)))
        self.assertEqual([note for title, note in listed if title == "Writer"], ["dokument"])
        self.assertNotIn("Commodore 128", [title for title, _note in listed])

    def test_the_computer_is_turned_off_from_sok_too_but_asks_first(self):
        found = engine([])
        for text, command in (("stäng av", ("klart", "power", "Stäng av")), ("starta om", ("klart", "power", "Starta om")),
                              ("logga ut", ("klart", "logout")), ("lås", ("klart", "lock")),
                              ("viloläge", ("klart", "power", "Vänteläge")), ("skriv ut", ("system-config-printer",))):
            self.assertEqual(found.find(text)[0].command, command, text)
        K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        self.assertEqual(K["command"](["power", "Stäng av"]), ["power", "Stäng av"])
        for answer, calls in ((False, 0), (True, 1)):
            with patch.dict(K["main"].__globals__, sure=lambda _label: answer), patch("subprocess.call", return_value=0) as call:
                self.assertEqual(K["main"]("power", "Stäng av"), 0)
            self.assertEqual(call.call_count, calls)

    def test_only_the_live_system_offers_to_install_itself(self):
        self.assertEqual(entries.items((), live=True)[0].title, "Installera KLART OS")
        self.assertEqual(engine([]).find("installera klart os")[:1] and
                         [i for i in engine([]).find("installera klart os") if i.command == ("klart", "install")], [])

    def test_a_question_to_the_ai(self):
        self.assertEqual(search.question(" ? hur byter jag skrivare "), "hur byter jag skrivare")
        self.assertIsNone(search.question("?"))
        self.assertIsNone(search.question("hur?"))

    def test_the_letters_typed_are_marked(self):
        mark = lambda title, text: [title[a:b] for a, b in search.spans(title, text)]
        self.assertEqual(mark("Årsredovisning 2025.pdf", "arsr 20"), ["Årsr", "20"])
        self.assertEqual(mark("Hyreskontrakt.pdf", "kontrakt"), ["kontrakt"])
        self.assertEqual(mark("Budget.ods", "bugdet"), [])
        self.assertEqual(mark("Straße.txt", "strasse"), ["Straße"])


class Remembered(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "klart/sok.json"
        self.now = 1767100000.0

    def tearDown(self):
        self.tmp.cleanup()

    def memory(self, enabled=True):
        return search.Memory(self.path, enabled, lambda: self.now)

    def test_what_is_opened_often_comes_first_and_fades(self):
        paths = ["Dokument/Rapport ett.odt", "Dokument/Rapport två.odt"]
        memory = self.memory()
        self.assertEqual(titles(engine(paths, memory=memory).find("rapport"))[0], "Rapport ett.odt")
        for _ in range(3):
            memory.note("/home/e/Dokument/Rapport två.odt")
        again = self.memory()
        self.assertEqual(titles(engine(paths, memory=again).find("rapport"))[0], "Rapport två.odt")
        self.assertAlmostEqual(again.weight("/home/e/Dokument/Rapport två.odt"), 4, 1)
        self.now += 86400 * 210
        self.assertLess(self.memory().weight("/home/e/Dokument/Rapport två.odt"), .02)

    def test_two_opened_within_a_second_keep_their_order(self):
        memory = self.memory()
        for key in ("a", "b", "c"):
            self.now += .05
            memory.note(key)
        self.assertEqual(self.memory().recent(), ["c", "b", "a"])

    def test_only_names_for_the_owner_only_and_not_for_ever(self):
        memory = self.memory()
        for n in range(search.Memory.KEEP + 20):
            memory.note(f"/home/e/{n}.txt")
        memory.note("program firefox-esr.desktop")
        kept = json.loads(self.path.read_text())
        self.assertEqual(len(kept), search.Memory.KEEP)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual({len(value) for value in kept.values()}, {2})  # How often and when: nothing else.

    def test_turned_off_nothing_is_read_or_written(self):
        self.memory().note("x")
        off = self.memory(False)
        self.assertEqual(off.weight("x"), 0)
        search.Memory.forget(self.path)
        off.note("y")
        self.assertFalse(self.path.exists())
        search.Memory.forget(self.path)  # Already gone.
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn('if not P["search_memory"] or updates.get("index_files") is False:', ui)

    def test_a_broken_file_is_an_empty_memory(self):
        self.path.parent.mkdir()
        for text in ("", "[]", "{\"a\": 1}", "{\"a\": [1, \"x\"]}", "inte json"):
            self.path.write_text(text)
            self.assertEqual(self.memory().recent(), [])

    def test_an_empty_search_starts_with_the_three_opened_last(self):
        memory = self.memory()
        for key in ("klart ai", "/home/e/Dokument/Rapport.odt", "/home/e/borta.txt", "program firefox-esr.desktop"):
            self.now += 60
            memory.note(key)
        names = titles(engine(["Dokument/Rapport.odt"], memory=memory).find(""))
        self.assertEqual(names[:5], ["Firefox", "Rapport.odt", "AI", "Utforskaren", "Terminal"])
        self.assertEqual(names.count("AI"), 1 + sum(label.startswith("AI" + entries.SEP) for label in entries.SETTINGS))


class Everyday(unittest.TestCase):
    """What people type for a setting goes to that setting, and the menu's names lead where they do there."""
    SCREEN, AWAY = ("klart", "settings", "Bildskärm"), ("klart", "settings", "Bildskärm", "När du är borta")
    FILES, POWER, SOUND = ("klart", "files"), ("klart", "power"), ("klart", "settings", "Ljud")
    WANTED = {**dict.fromkeys(("skärm", "skarm", "skärminställningar", "upplösning", "hdmi", "display", "större text",
                                  "texten större", "gör texten större", "textstorlek", "bigger text", "text size"), SCREEN),
              "skärmsläckare": AWAY, "skärms": AWAY, "ström": POWER, "strom": POWER, "str": POWER,
              "starta om": ("klart", "power", "Starta om"), "byt bakgrund": ("klart", "settings", "Skrivbord", "Bakgrund"),
              "wifi": ("klart", "settings", "Nätverk"), "wi-fi": ("klart", "settings", "Nätverk"), "volym": SOUND,
              **dict.fromkeys(("filer", "files", "utforskaren", "mappar"), FILES),
              "word": ("klart", "writer"), "excel": ("klart", "calc")}

    def firsts(self, one):
        return {text: (one.find(text) or [search.Item("", "", (), "own")])[0].command for text in self.WANTED}

    def test_the_first_row_with_only_klarts_own(self):
        self.assertEqual(self.firsts(search.Search(entries.items([]))), self.WANTED)

    def test_the_same_in_english_with_english_words(self):
        import lang
        wanted = {**dict.fromkeys(("screen", "display", "resolution", "bigger text", "make text bigger", "text size"), self.SCREEN),
                  **dict.fromkeys(("files", "folders", "explorer", "file manager"), self.FILES),
                  **dict.fromkeys(("colours", "colors", "theme"), ("klart", "settings", "Skrivbord", "Färgtema")),
                  **dict.fromkeys(("change background", "background", "wallpaper"), ("klart", "settings", "Skrivbord", "Bakgrund")),
                  **dict.fromkeys(("restart", "reboot"), ("klart", "power", "Starta om")),
                  **dict.fromkeys(("shut down", "shutdown", "turn off"), ("klart", "power", "Stäng av")),
                  **dict.fromkeys(("log out", "sign out"), ("klart", "logout")),
                  **dict.fromkeys(("keyboard", "shortcuts", "keyboard shortcuts"), ("klart", "shortcuts")),
                  "power": self.POWER, "screensaver": self.AWAY, "recycle bin": ("klart", "trash"), "volume": self.SOUND,
                  "wifi": ("klart", "settings", "Nätverk"), "install": ("klart", "apps"), "word": ("klart", "writer"),
                  "calculator": ("klart", "calc"), "get started": ("klart", "welcome"), "models": ("klart", "models")}
        lang.use("en")
        try:
            one = search.Search(entries.items([], "en"))
            self.assertEqual({text: (one.find(text) or [search.Item("", "", (), "own")])[0].command for text in wanted}, wanted)
        finally:
            lang.use("sv")

    def test_the_menus_names_lead_to_the_same_places(self):
        import backdrop
        import lang
        one, english = search.Search(entries.items([])), lang.texts("en")
        for title, command in filter(None, backdrop.MENU):
            if command[1] != "search":  # That is where they are typed.
                for name in (title, english.get(title, title)):
                    self.assertEqual(one.find(name.replace(" …", ""))[0].command, command, name)

    def test_nor_do_a_battery_windows_or_habits_change_it(self):
        battery = search.Item("Batteri", "64 %, räcker ungefär 3 timmar", ("klart", "settings", "System", "Datorns hälsa"), "setting",
                              "batteri battery laddning laddare ström tid kvar")
        windows = [search.window_item(0, "Bildskärm  ·  Utforskaren", "Utforskaren", 1), search.window_item(1, "Terminal", "", 2)]
        with tempfile.TemporaryDirectory() as folder:
            memory = search.Memory(Path(folder) / "sok.json")
            for key in ["klart power Starta om", "klart power Stäng av", "klart settings Bildskärm När du är borta"] * 12:
                memory.note(key)
            one = search.Search(entries.items([]) + [battery], None, memory, windows, "/home/e")
            found = self.firsts(one)
            self.assertEqual(found["ström"], self.POWER)
            self.assertEqual({key: found[key] for key in self.WANTED if key != "str"},
                             {key: want for key, want in self.WANTED.items() if key != "str"})
            self.assertNotIn("Starta om", titles(one.find(""))[:8], "what ends the session is never first for having been used")
            for text in ("str", "strö", "ström", "strömm"):
                self.assertNotIn(one.find(text)[0].command[2:], (("Starta om",), ("Stäng av",)), text)


class Reserve(unittest.TestCase):
    def test_the_launchers_simpler_search_has_the_same_lists(self):
        K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        self.assertIs(K["CORE"], entries.CORE)
        self.assertIs(K["SETTINGS"], entries.SETTINGS)
        self.assertEqual({command[2] for command in entries.SESSION.values() if command[1] == "power" and command[2:]},
                         set(K["POWER"]) - {"Logga ut"})
        self.assertEqual((entries.SEP, findex.SEP), (K["SEP"], K["SEP"]))
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn('subprocess.Popen(["klart", "search"], start_new_session=True, env={**os.environ, "KLART_RESERV": "1"})', ui)


if __name__ == "__main__":
    unittest.main()
