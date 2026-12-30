"""Fortsätt: which projects, and which files, from what Sök remembers. No GTK."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "desktop"), str(ROOT / "tests")]
import entries  # noqa: E402
import projects  # noqa: E402
import search  # noqa: E402

HOME = "/home/e"
BOOK, APP = f"{HOME}/Dokument/Manus/En biljett", f"{HOME}/Projekt/nara"
HOUR = 3600.0


class Memory:
    enabled = True

    def __init__(self, opened):
        self.opened = {f"{HOME}/{path}": (1.0, when * HOUR) for path, when in opened.items()}

    def recent(self):
        return []

    def weight(self, _key):
        return 0


class Latest(unittest.TestCase):
    def latest(self, opened, gone=()):
        real = {f"{HOME}/{path}" for path in opened if path not in gone} | {f"{APP}/.git", f"{APP}/lib/deep/Makefile.txt"}
        return projects.latest(Memory(opened).opened, HOME, real.__contains__)

    def test_the_last_project_first_with_the_files_of_its_last_sitting(self):
        found = self.latest({"Dokument/Manus/En biljett/Kapitel 1.odt": 10, "Dokument/Manus/En biljett/Kapitel 12.odt": 101,
                             "Dokument/Manus/En biljett/Synopsis.odt": 99, "Projekt/nara/lib/main.dart": 200,
                             "Projekt/nara/lib/deep/a.dart": 198, "Projekt/nara/README.md": 199})
        self.assertEqual([(one.folder, one.code) for one in found], [(APP, True), (BOOK, False)])
        self.assertEqual([Path(path).name for path in found[0].files], ["main.dart", "README.md", "a.dart"])
        self.assertEqual([Path(path).name for path in found[1].files], ["Kapitel 12.odt", "Synopsis.odt"])  # Not last week's.

    def test_places_are_not_projects(self):
        self.assertEqual(self.latest({"Hämtningar/faktura.pdf": 5, "lapp.txt": 6, "Dokument/brev.odt": 7,
                                      "Anteckningar/Bok/Allmänt/Inköp.md": 8}), [])
        outside = {"/etc/fstab": (1.0, 5.0), "/home/eva/Dokument/x/y.txt": (1.0, 5.0), "program firefox-esr.desktop": (3.0, 9.0),
                   f"{HOME}/Dokument/Manus/": (1.0, 9.0)}
        self.assertEqual(projects.latest(outside, HOME, lambda _path: True), [])

    def test_files_that_have_gone_and_too_many_windows(self):
        opened = {f"Dokument/Resor/{n}.odt": 50 - n / 10 for n in range(12)}
        self.assertEqual(len(self.latest(opened)[0].files), projects.FILES)
        self.assertEqual(self.latest(opened, gone=opened), [])
        self.assertEqual(Path(self.latest(opened, gone=("Dokument/Resor/0.odt",))[0].files[0]).name, "1.odt")

    def test_only_when_asked_for(self):
        for words, rest in ((["fortsatt"], []), (["forts"], []), (["fortsatt", "bil"], ["bil"]), (["continue"], []),
                            (["fort"], None), (["fortsattning"], None), (["bil", "fortsatt"], None), ([], None)):
            self.assertEqual(projects.asked(words), rest, words)


class InSok(unittest.TestCase):
    def setUp(self):
        self.real = projects.os.path.exists
        opened = {"Dokument/Manus/En biljett/Kapitel 12.odt": 101, "Dokument/Manus/En biljett/Synopsis.odt": 99,
                  "Projekt/nara/lib/main.dart": 90}
        self.addCleanup(setattr, projects.latest, "__defaults__", projects.latest.__defaults__)
        projects.latest.__defaults__ = (({f"{HOME}/{path}" for path in opened} | {f"{APP}/.git"}).__contains__,)
        paths = [f"{HOME}/{path}" for path in opened] + [f"{HOME}/Dokument/Fortbildning.pdf"]
        self.search = search.Search(entries.items(()), search.Files((paths, [0] * len(paths)), HOME), Memory(opened), (), HOME)

    def test_the_rows(self):
        found = self.search.find("fortsätt")
        self.assertEqual([(item.title, item.note, item.kind) for item in found[:2]],
                         [("En biljett", "Kapitel 12.odt, Synopsis.odt", "project"), ("nara", "main.dart", "project")])
        self.assertEqual(found[0].command, ("project", f"{BOOK}/Kapitel 12.odt", f"{BOOK}/Synopsis.odt"))
        self.assertEqual(found[1].command, ("project", "--folder", f"{APP}/lib/main.dart"))
        self.assertEqual([item.title for item in self.search.find("fortsätt nara") if item.kind == "project"], ["nara"])
        self.assertEqual([item.title for item in self.search.find("continue synopsis") if item.kind == "project"], ["En biljett"])

    def test_the_word_is_told_in_the_language_of_the_interface(self):
        import lang
        import shortcuts
        told = {"sv": "fortsätt", "en": "continue"}
        for language, word in told.items():
            lang.use(language)
            try:
                keys = [key for section in shortcuts.sections() for key, _what in section[1]]
                self.assertIn(word, keys)
                self.assertEqual(self.search.find(word)[0].kind, "project")
            finally:
                lang.use("sv")

    def test_nowhere_else(self):
        for text in ("", "fort", "biljett", "nara", "kapitel"):
            self.assertNotIn("project", [item.kind for item in self.search.find(text)], text)
        self.assertEqual(self.search.find("fort")[0].title, "Fortbildning.pdf")
        without = search.Search(entries.items(()), None, None, (), HOME)
        self.assertNotIn("project", [item.kind for item in without.find("fortsätt")])


if __name__ == "__main__":
    unittest.main()
