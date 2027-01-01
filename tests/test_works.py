"""Tråden: what belongs to a work, where it stood, and how Wayfire is asked. No GTK."""
import json
from pathlib import Path
import socket
import stat
import struct
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import compositor  # noqa: E402
import projects  # noqa: E402
import search  # noqa: E402
import works  # noqa: E402
from works import FILE, NOTE, TERMINAL, Thing  # noqa: E402

HOME = "/home/e"
NOVEL, APP = f"{HOME}/Dokument/Romanen", f"{HOME}/Projekt/vader"
CHAPTER, LIGHT = f"{NOVEL}/Kapitel 3.odt", f"{HOME}/Bilder/fyren.jpg"
PEOPLE = f"{HOME}/Anteckningar/Romanen/Allmänt/Personer.md"
CODE = f"{APP}/lib/main.dart"
REAL = {CHAPTER, LIGHT, PEOPLE, CODE, NOVEL, APP, f"{APP}/.git", f"{NOVEL}/Kapitel 4.odt"}


class Together(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "klart/arbeten.json"
        self.works = self.fresh()

    def fresh(self, enabled=True):
        return works.Works(self.path, HOME, enabled, REAL.__contains__)

    def paths(self, folder=NOVEL):
        return [thing.path for thing in self.works.all[folder].things]

    def test_a_novel_is_a_chapter_a_picture_and_a_page(self):
        box = [.05, .1, .45, .8]
        self.works.note([Thing(FILE, CHAPTER, box), Thing(FILE, LIGHT), Thing(NOTE, PEOPLE)], 1000)
        self.assertEqual(self.paths(), [CHAPTER, LIGHT, PEOPLE])
        kept = self.fresh().all[NOVEL]  # Also tomorrow.
        self.assertEqual((kept.things[0].box, kept.things[1].box), (box, None))
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode) & 0o077, 0)

    def test_the_page_in_front_belongs_to_the_work_behind_it(self):
        self.works.note([Thing(NOTE, PEOPLE), Thing(FILE, CHAPTER)], 1000)
        self.assertEqual(self.paths(), [PEOPLE, CHAPTER])

    def test_alone_they_are_no_work(self):
        self.works.note([Thing(NOTE, PEOPLE)], 1000)
        self.works.note([Thing(FILE, LIGHT)], 1010)
        self.works.note([Thing(TERMINAL, HOME)], 1020)
        self.assertEqual((self.works.all, self.path.exists()), ({}, False))

    def test_two_works_at_once_keep_apart(self):
        self.works.note([Thing(FILE, CODE), Thing(TERMINAL, APP), Thing(FILE, CHAPTER)], 1000)
        self.assertEqual(self.paths(APP), [CODE, APP])
        self.assertNotIn(NOVEL, self.works.all)
        self.works.note([Thing(FILE, CHAPTER), Thing(FILE, CODE), Thing(TERMINAL, APP)], 1060)
        self.assertEqual(self.paths(NOVEL), [CHAPTER])

    def test_closing_for_the_night_does_not_take_it_apart(self):
        self.works.note([Thing(FILE, CHAPTER), Thing(FILE, LIGHT), Thing(NOTE, PEOPLE)], 1000)
        self.works.note([Thing(FILE, CHAPTER), Thing(FILE, LIGHT)], 1020)
        self.works.note([Thing(FILE, CHAPTER)], 1030)
        self.works.note([], 1035)
        self.assertEqual(set(self.paths()), {CHAPTER, LIGHT, PEOPLE})
        # Nor does opening one of them the next morning, until it has been worked with for a while.
        self.works.note([Thing(FILE, CHAPTER)], 90000)
        self.assertEqual(len(self.paths()), 3)
        for minute in range(1, 20):
            self.works.note([Thing(FILE, CHAPTER)], 90000 + 60 * minute)
        self.assertEqual(self.paths(), [CHAPTER])

    def test_a_maximized_window_keeps_the_place_it_had(self):
        self.works.note([Thing(FILE, CHAPTER, [.1, .1, .5, .5])], 1000)
        self.works.note([Thing(FILE, CHAPTER, None)], 1010)
        self.assertEqual(self.works.all[NOVEL].things[0].box, [.1, .1, .5, .5])

    def test_turned_off_nothing_is_kept(self):
        self.works.note([Thing(FILE, CHAPTER)], 1000)
        self.works.forget()
        self.assertFalse(self.path.exists())
        off = self.fresh(False)
        self.assertIsNone(off.note([Thing(FILE, CHAPTER)], 1010))
        self.assertFalse(self.path.exists())

    def test_a_broken_file_is_no_file(self):
        self.path.parent.mkdir()
        for text in ("{", "[]", '{"/a": {"when": "x"}}', '{"/a": 1}'):
            self.path.write_text(text)
            self.assertEqual(self.fresh().all, {})

    def test_only_when_something_changed_is_it_written(self):
        self.works.note([Thing(FILE, CHAPTER)], 1000)
        self.path.unlink()
        self.works.note([Thing(FILE, CHAPTER)], 1060)
        self.assertFalse(self.path.exists())
        self.works.note([Thing(FILE, CHAPTER), Thing(NOTE, PEOPLE)], 1070)
        self.assertTrue(self.path.exists())


class Titles(unittest.TestCase):
    def test_the_file_a_title_names(self):
        known = works.names([CHAPTER, f"{NOVEL}/Kapitel 13.odt", LIGHT, f"{APP}/lib/main.dart", f"{HOME}/Projekt/nara/main.dart", "/home/e/Makefile"])
        for title, path in (("Kapitel 3.odt — LibreOffice Writer", CHAPTER), ("fyren.jpg", LIGHT),
                            ("main.dart - nara - VSCodium", f"{HOME}/Projekt/nara/main.dart"), ("main.dart", None),
                            ("Kapitel 13.odt — LibreOffice Writer", f"{NOVEL}/Kapitel 13.odt"), ("Makefile - x", None), ("", None)):
            self.assertEqual(works.shown_by(title, known), path, title)


class Listed(unittest.TestCase):
    def merged(self, opened, all_works):
        latest = projects.latest(opened, HOME, REAL.__contains__)
        return works.merged(latest, all_works, HOME, REAL.__contains__)

    def test_what_was_open_together_is_what_fortsatt_shows(self):
        work = works.Work(NOVEL, 2000, [Thing(FILE, CHAPTER), Thing(FILE, LIGHT), Thing(NOTE, PEOPLE)])
        found = self.merged({CHAPTER: (1, 1900), CODE: (1, 1000)}, {NOVEL: work})
        self.assertEqual([project.name for project in found], ["Romanen", "vader"])
        item = search.project_item(found[0])
        self.assertEqual(item.note, "Kapitel 3.odt, fyren.jpg och sidan Personer")
        self.assertEqual(item.command, ("project", CHAPTER, LIGHT))
        self.assertEqual(search.project_item(found[1]).note, "main.dart")

    def test_what_is_gone_is_left_out(self):
        work = works.Work(NOVEL, 2000, [Thing(FILE, f"{NOVEL}/borta.odt"), Thing(FILE, CHAPTER)])
        self.assertEqual([thing.path for thing in self.merged({}, {NOVEL: work})[0].things], [CHAPTER])
        self.assertEqual(self.merged({}, {f"{HOME}/Dokument/Borta": works.Work(f"{HOME}/Dokument/Borta", 1, [Thing(FILE, LIGHT)])}), [])

    def test_opened_later_from_sok_is_newer(self):
        work = works.Work(NOVEL, 2000, [Thing(FILE, CHAPTER)])
        later = self.merged({f"{NOVEL}/Kapitel 4.odt": (1, 9000)}, {NOVEL: work})[0]
        self.assertEqual((later.files, later.things), ([f"{NOVEL}/Kapitel 4.odt"], []))


class Places(unittest.TestCase):
    def test_there_and_back(self):
        screen = (0, 0, 2560, 1440)
        self.assertEqual(tuple(map(round, compositor.real(compositor.share((128, 144, 1280, 1080), screen), screen))), (128, 144, 1280, 1080))

    def test_on_a_smaller_screen_it_is_all_there(self):
        part = compositor.share((2000, 700, 560, 740), (0, 0, 2560, 1440))
        x, y, width, height = compositor.real(part, (100, 0, 1280, 720))
        self.assertTrue(x >= 100 and y >= 0 and x + width <= 1380 and y + height <= 720 and width >= 200)
        self.assertEqual(compositor.real([-3, 5, 9, 0], (0, 0, 1000, 800)), (0, 680, 1000, 120))


class Line(unittest.TestCase):
    """The socket, with a Wayfire that answers, goes away and comes back."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path, self.asked, self.answers = f"{tmp.name}/w.socket", [], []
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(self.server.close)
        self.server.bind(self.path)
        self.server.listen()
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            try:
                line, _ = self.server.accept()
            except OSError:
                return
            while head := line.recv(4):
                self.asked.append(json.loads(line.recv(struct.unpack("=I", head)[0])))
                answer = self.answers.pop(0)
                if answer is None:
                    break  # Hangs up, as when Wayfire is started again.
                data = json.dumps(answer).encode()
                line.sendall(struct.pack("=I", len(data)) + data)
            line.close()

    def test_views_in_the_order_they_were_used(self):
        self.answers = [[{"role": "toplevel", "mapped": True, "id": 1, "last-focus-timestamp": 5},
                         {"role": "desktop-environment", "mapped": True, "id": 2, "last-focus-timestamp": 9},
                         {"role": "toplevel", "mapped": True, "id": 3, "last-focus-timestamp": 7}], {"result": "ok"}]
        wayfire = compositor.Wayfire(self.path)
        self.assertEqual([view["id"] for view in wayfire.views()], [3, 1])
        wayfire.place(3, (1.4, 2, 300.6, 400))
        self.assertEqual(self.asked[1], {"method": "window-rules/configure-view", "data": {
            "id": 3, "geometry": {"x": 1, "y": 2, "width": 301, "height": 400}}})

    def test_a_line_that_was_cut_is_drawn_again_and_an_error_is_an_error(self):
        wayfire = compositor.Wayfire(self.path)
        self.answers = [[], None, [], {"error": "No such view"}]
        self.assertEqual(wayfire.ask("a"), [])
        self.assertEqual(wayfire.ask("b"), [])
        self.assertEqual([one["method"] for one in self.asked], ["a", "b", "b"])
        with self.assertRaises(OSError):
            wayfire.focus(9)

    def test_without_wayfire(self):
        for path in ("", "/nonexistent/w.socket"):
            with self.assertRaises(OSError):
                compositor.Wayfire(path).views()
