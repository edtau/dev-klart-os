from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import json
import os
import runpy
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import findex  # noqa: E402
M = runpy.run_path(str(ROOT / "desktop/model.py"))
K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))


def tree(root, names):
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()


class Scan(TestCase):
    def test_names_only_without_hidden_links_or_build_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            tree(home, ["rapport.txt", ".dold/hemlig.txt", "Projekt/.git/HEAD",
                        "Projekt/node_modules/x.js", "Projekt/__pycache__/a.pyc",
                        "Projekt/kod; $(rm -rf).py", "Projekt/rad\nbrytning"])
            (home / "länk").symlink_to(home / ".dold")
            (home / "fillänk").symlink_to(home / "rapport.txt")
            os.mkfifo(home / "rör")
            (home / "rapport.txt").write_text("innehåll som aldrig ska indexeras")
            files, dirs = findex.scan(findex.roots([], home))
            self.assertEqual(sorted(files), [str(home / "Projekt/kod; $(rm -rf).py"), str(home / "rapport.txt")])
            self.assertEqual(dirs, [home, home / "Projekt"])
            index = home / "cache/filnamn.idx"
            findex.write(index, files)
            self.assertNotIn("innehåll", index.read_text())

    def test_breadth_first_limits_keep_shallow_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            tree(home, ["a/b/c/d/djup.txt", "ytlig.txt", "a/mellan.txt"])
            files, _ = findex.scan([home], limit=2)
            self.assertEqual(files, [str(home / "ytlig.txt"), str(home / "a/mellan.txt")])
            files, _ = findex.scan([home], depth=1)
            self.assertNotIn(str(home / "a/b/c/d/djup.txt"), files)
            files, _ = findex.scan([home], budget=1)
            self.assertLessEqual(len(files), 1)

    def test_unreadable_folder_does_not_stop_the_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            tree(home, ["låst/x.txt", "öppen/y.txt"])
            real = os.scandir
            def guarded(path):
                if Path(path).name == "låst":
                    raise PermissionError(path)
                return real(path)
            with patch("findex.os.scandir", guarded):
                files, dirs = findex.scan([home])
            self.assertEqual(files, [str(home / "öppen/y.txt")])
            self.assertNotIn(home / "låst", dirs)

    def test_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            tree(home, ["Dokument/Manus/x", "Bilder/y"])
            (home / "länk").symlink_to(home / "Bilder")
            self.assertEqual(findex.roots([], home), [home])
            chosen = [str(home / "Dokument/Manus"), str(home / "Bilder"), str(home / "Dokument"),
                      "relativ", str(home / "saknas"), str(home / "länk"), str(home / "Bilder/")]
            self.assertEqual(findex.roots(chosen, home), [home / "Bilder", home / "Dokument"])


class Storage(TestCase):
    def test_roundtrip_private_and_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache/klart/filnamn.idx"
            self.assertIsNone(findex.read(path))
            findex.write(path, ["/home/a/Åäö.txt", "/home/a/b c.txt"])
            self.assertEqual(findex.read(path), ["/home/a/Åäö.txt", "/home/a/b c.txt"])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
            with patch("os.replace", side_effect=OSError("full")):
                with self.assertRaises(OSError):
                    findex.write(path, [])
            self.assertEqual(len(findex.read(path)), 2)
            self.assertEqual(list(path.parent.iterdir()), [path])
            findex.write(path, [])
            self.assertEqual(findex.read(path), [])

    def test_reject_foreign_or_damaged_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "idx"
            path.write_text("annat format\n/x\n")
            self.assertIsNone(findex.read(path))
            path.write_text(findex.HEADER + "\n/ok\nrelativ\n/tab\there\n")
            self.assertEqual(findex.read(path), ["/ok"])
            path.write_bytes(findex.HEADER.encode() + b"\n/\xff\n")
            self.assertIsNone(findex.read(path))

    def test_location_and_label(self):
        home = Path("/home/eddie")
        self.assertEqual(findex.index_path(home, {}), home / ".cache/klart/filnamn.idx")
        self.assertEqual(findex.index_path(home, {"XDG_CACHE_HOME": "/tmp/c"}), Path("/tmp/c/klart/filnamn.idx"))
        self.assertEqual(findex.index_path(home, {"XDG_CACHE_HOME": "rel"}), home / ".cache/klart/filnamn.idx")
        self.assertEqual(findex.label("/home/eddie/Dokument/a.txt", home), "a.txt  ·  Dokument")
        self.assertEqual(findex.label("/home/eddie/a.txt", home), "a.txt  ·  hem")
        self.assertEqual(findex.label("/media/usb/a.txt", home), "a.txt  ·  /media/usb")
        self.assertEqual(findex.label("/a.txt", home), "a.txt  ·  /")


class Fake:
    """Run background work on demand and record monitors and timers."""

    def __init__(self):
        self.jobs, self.timers, self.watched = [], {}, []

    def monitor(self, path, callback):
        watch = SimpleNamespace(path=path, fire=callback, cancelled=False)
        watch.cancel = lambda: setattr(watch, "cancelled", True)
        self.watched.append(watch)
        return watch

    def schedule(self, ms, fn):
        handle = len(self.timers) + 1
        self.timers[handle] = fn
        return handle

    def unschedule(self, handle):
        del self.timers[handle]

    def submit(self, work, done):
        self.jobs.append((work, done))

    def finish(self):
        work, done = self.jobs.pop(0)
        try:
            result = work()
        except Exception as err:
            result = err
        done(result)

    def watcher(self, path):
        return findex.Watcher(path, self.monitor, self.schedule, self.unschedule, self.submit)


class Watching(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "hem"
        tree(self.home, ["a.txt", "Projekt/b.txt"])
        self.path = Path(self.tmp.name) / "cache/filnamn.idx"
        self.fake = Fake()
        self.w = self.fake.watcher(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def active(self):
        return [m.path for m in self.fake.watched if not m.cancelled]

    def test_build_watch_and_debounce(self):
        self.w.configure(True, [self.home])
        self.assertTrue(self.w.running)
        self.fake.finish()
        self.assertEqual(self.w.count, 2)
        self.assertEqual(sorted(self.active()), [self.home, self.home / "Projekt"])
        (self.home / "Projekt/ny.txt").touch()
        for _ in range(5):
            self.fake.watched[1].fire()
        self.assertEqual(len(self.fake.timers), 1)
        self.fake.timers.popitem()[1]()
        self.fake.finish()
        self.assertIn(str(self.home / "Projekt/ny.txt"), findex.read(self.path))
        self.assertEqual(len(self.active()), 2)

    def test_change_during_scan_is_not_lost(self):
        self.w.configure(True, [self.home])
        self.w.rebuild()
        self.assertEqual(len(self.fake.jobs), 1)
        (self.home / "sen.txt").touch()
        self.fake.finish()
        self.assertEqual(len(self.fake.jobs), 1)
        self.fake.finish()
        self.assertIn(str(self.home / "sen.txt"), findex.read(self.path))

    def test_new_folders_replace_a_running_scan(self):
        self.w.configure(True, [self.home])
        self.w.configure(True, [self.home / "Projekt"])
        self.fake.finish()
        self.assertEqual(self.active(), [])
        self.fake.finish()
        self.assertEqual(findex.read(self.path), [str(self.home / "Projekt/b.txt")])
        self.assertEqual(self.active(), [self.home / "Projekt"])

    def test_turning_off_removes_names_even_mid_scan(self):
        self.w.configure(True, [self.home])
        self.fake.finish()
        self.w.rebuild()
        self.w.configure(False, [])
        self.assertFalse(self.path.exists())
        self.assertEqual(self.active(), [])
        self.fake.finish()
        self.assertFalse(self.path.exists())
        self.assertEqual(self.fake.jobs, [])
        self.w.changed()
        self.assertEqual(self.fake.timers, {})

    def test_failed_write_is_reported_and_keeps_old_index(self):
        self.w.configure(True, [self.home])
        self.fake.finish()
        before = findex.read(self.path)
        with patch("os.replace", side_effect=OSError("Disken är full")):
            self.w.rebuild()
            self.fake.finish()
        self.assertIn("full", str(self.w.error))
        self.assertEqual(findex.read(self.path), before)


class Settings(TestCase):
    def test_folder_preferences_are_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preferences.json"
            prefs = M["Preferences"](path)
            self.assertEqual((prefs.values["index_files"], prefs.values["index_folders"]), (True, []))
            prefs.values["index_folders"].append("/x")
            self.assertEqual(M["Preferences"](path).values["index_folders"], [])
            for bad in (["relativ"], [1], ["/a\0b"], ["/rad\nbrytning"], ["/x"] * 33, "/x"):
                with self.assertRaises(ValueError):
                    prefs.change(index_folders=bad)
            prefs.change(index_folders=["/home/eddie/Dokument"], index_files=False)
            saved = M["Preferences"](path).values
            self.assertEqual((saved["index_files"], saved["index_folders"]), (False, ["/home/eddie/Dokument"]))
            path.write_text(json.dumps({"index_folders": ["ok", "/x"], "dark": True}))
            loaded = M["Preferences"](path).values
            self.assertEqual((loaded["index_folders"], loaded["dark"]), ([], True))


class Launcher(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        tree(self.home, ["Dokument/rapport.txt", "gammal.txt"])
        self.env = {"XDG_CACHE_HOME": str(self.home / ".cache")}
        self.choices = K["file_choices"]
        self.choices.__globals__["sys"].path.insert(0, str(ROOT / "desktop"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_index_is_used_and_can_be_turned_off(self):
        findex.write(findex.index_path(self.home, self.env), [str(self.home / "Dokument/rapport.txt")])
        on = self.choices(self.home, {"index_files": True}, self.env)
        self.assertEqual(on, {"rapport.txt  ·  Dokument": ("xdg-open", str(self.home / "Dokument/rapport.txt"))})
        self.assertEqual(self.choices(self.home, {"index_files": False}, self.env), {})

    def test_bounded_walk_before_first_index(self):
        found = self.choices(self.home, {"index_files": True}, self.env)
        self.assertEqual(set(found), {"rapport.txt  ·  Dokument", "gammal.txt  ·  hem"})

    def test_a_short_menu_is_as_tall_as_its_rows(self):
        """Ström has three rows: fuzzel gets --lines 3, not ten rows of empty panel."""
        choose = K["choose"]
        seen = []
        def run(command, **kwargs):
            seen.append(command)
            return SimpleNamespace(returncode=1, stdout="")
        with patch.dict(choose.__globals__, look=lambda title, placeholder: ["--prompt", title, "--lines", "10"]):
            choose(["Vänteläge", "Starta om", "Stäng av"], "Ström", run=run)
            choose([f"rad {n}" for n in range(30)], "Sök", run=run)
        self.assertEqual(seen[0][seen[0].index("--lines") + 1], "3")
        self.assertEqual(seen[1][seen[1].index("--lines") + 1], "10")

    def test_removed_file_is_not_opened(self):
        main = K["main"]
        gone = str(self.home / "borta.txt")
        replies = iter(["borta.txt  ·  hem", None])
        fake_gio = SimpleNamespace(AppInfo=SimpleNamespace(get_all=lambda: []))
        shown = []
        def choose(entries, title, placeholder="", typed=None):
            shown.append(list(entries))
            return next(replies)
        with patch.dict(main.__globals__, choose=choose, preferences=lambda: {},
                        file_choices=lambda *a: {"borta.txt  ·  hem": ("xdg-open", gone)}), \
                patch.dict(sys.modules, {"gi.repository": SimpleNamespace(Gio=fake_gio)}), \
                patch("subprocess.call") as call:
            self.assertEqual(main("search"), 0)
            call.assert_not_called()
        self.assertEqual(shown[1], ["Filen finns inte längre"])
        self.assertLess(shown[0].index("Inställningar"), shown[0].index("borta.txt  ·  hem"))
        self.assertEqual(shown[0][:2], ["Utforskaren", "Terminal"])  # An empty search starts with KLART.
