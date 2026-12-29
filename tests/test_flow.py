"""Install Flow from the staged desktop and run the actual audio renderer without a GPU."""
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
import wave
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import catalog  # noqa: E402

H = runpy.run_path(str(ROOT / "packaging/klart-program"))
D = runpy.run_path(str(ROOT / "scripts/desktop-deb"))


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.share = self.root / "usr/share/klart"
        self.offer = catalog.BY_KEY["flow"]
        self.paths = H["kit_paths"](self.offer, self.root, self.share)

    def action(self, verb):
        def offline(*args, **kwargs):
            self.fail("Flow must never call apt or download")
        return H["main"]([verb, "flow"], catalog, offline, offline, self.root, self.share, offline)

    def test_find_install_play_remove(self):
        rows = catalog.entries([], lambda _: False)
        self.assertEqual([x.key for x in rows if catalog.matches(x, "flow", "media", True)], ["flow"])
        self.assertTrue(self.offer.local)
        self.assertNotIn("apt-get", " ".join(catalog.terminal_command(self.offer)))
        D["build_flow"](self.share / "flow")
        program, link, menu, icon = self.paths
        for _ in range(2):
            self.assertEqual(self.action("install"), 0)
        self.assertTrue(all(x.is_symlink() and x.is_file() for x in (link, menu, icon)))
        self.assertTrue(os.access(link, os.X_OK))
        self.assertIn("Exec=klart-flow", menu.read_text())
        rows = catalog.entries([(menu.name, "KLART Flow", "", "AudioVideo;Music;", "klart-flow")],
                               lambda _: False, "en")
        self.assertEqual([(x.offer, x.category) for x in rows if x.name == "KLART Flow"], [("flow", "media")])
        hashes = set()
        for mode in ("fokus", "driv", "balans", "skapa", "vila"):
            path = self.root / (mode + ".wav")
            subprocess.run([link, "--mode", mode, "--seed", "777", "--seconds", "1", "--wav", path],
                           check=True, timeout=15)
            with wave.open(str(path)) as f:
                self.assertEqual((f.getnchannels(), f.getframerate(), f.getnframes()), (2, 48000, 48000))
                data = f.readframes(48000)
                self.assertTrue(any(data))
                hashes.add(data)
        self.assertEqual(len(hashes), 5)
        for _ in range(2):
            self.assertEqual(self.action("remove"), 0)
        self.assertTrue(program.is_file())
        self.assertFalse(any(os.path.lexists(p) for p in (link, menu, icon)))
        self.assertTrue(path.exists())

    def test_no_overwrites_or_partial_install(self):
        self.share = ROOT / "packaging"
        _, link, menu, icon = self.paths
        icon.parent.mkdir(parents=True)
        icon.write_text("someone else's file")
        self.assertEqual(self.action("install"), 1)
        self.assertFalse(link.is_symlink() or menu.is_symlink())
        self.assertEqual(self.action("remove"), 0)
        self.assertEqual(icon.read_text(), "someone else's file")

    def test_presets_prompts_and_ollama(self):
        D["build_flow"](self.share / "flow")
        core = runpy.run_path(str(self.share / "flow/core.py"))
        mix, mins = core["rules"]("Fokus, mörk bas i två timmar, 119 BPM", core["preset"]())
        self.assertEqual((mix.mode, mix.bass, mix.tempo, mins), (0, 86, 119, 120))
        prefs = {}
        core["learn"](prefs, mix)
        self.assertGreater(core["preset"](0, prefs=prefs).bass, 65)
        result = dict(mode=1, tempo=117, energy=60, pulse=50, light=20, bass=70, minutes=45)
        for bpm in (117, 900):
            replies = iter([{"models": [{"name": "mini", "size": 500}]},
                            {"response": json.dumps(dict(result, tempo=bpm))}])
            with patch.dict(core["interpret"].__globals__, ollama=lambda *a: next(replies)):
                if bpm == 117:
                    self.assertEqual(core["interpret"]("test")[1:], (45, "mini"))
                else:
                    self.assertRaises(ValueError, core["interpret"], "test")


class WithoutCompiler(unittest.TestCase):
    """A KLART computer building a trial package has no C compiler (CLAUDE.md, Prova en ändring)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.digest = hashlib.sha256((ROOT / "packaging/flow/flow.c").read_bytes()).hexdigest()

    def installed(self, digest):
        place = self.tmp / "installed"
        place.mkdir(exist_ok=True)
        (place / "libflow.so").write_bytes(b"engine")
        (place / "flow.c.sha256").write_text(digest + "\n")
        return place

    def test_the_installed_engine_from_the_same_source_is_used(self):
        dest = self.tmp / "out/flow"
        self.assertTrue(D["build_flow"](dest, cc="", installed=self.installed(self.digest)))
        self.assertEqual((dest / "libflow.so").read_bytes(), b"engine")
        self.assertEqual((dest / "flow.c.sha256").read_text().strip(), self.digest)
        self.assertTrue((dest / "klart-flow").is_file() and (dest / "gui.py").is_file())

    def test_otherwise_the_package_goes_without_flow(self):
        dest = self.tmp / "out/flow"
        for place in (self.tmp / "nothing", self.installed("0" * 64)):
            with patch("sys.stderr", new_callable=io.StringIO) as said:
                self.assertFalse(D["build_flow"](dest, cc="", installed=place))
            self.assertIn("utan KLART Flow", said.getvalue())
            self.assertFalse(dest.exists(), "nothing half-copied")

    def test_the_store_offers_flow_only_where_its_files_are(self):
        offer = catalog.BY_KEY["flow"]
        self.assertFalse(catalog.bundled(offer, here=self.tmp / "klart"))
        (self.tmp / "klart/flow").mkdir(parents=True)
        (self.tmp / "klart/flow/klart-flow").write_text("#!/bin/sh\n")
        self.assertTrue(catalog.bundled(offer, here=self.tmp / "klart"))
        self.assertTrue(catalog.bundled(catalog.BY_KEY["gimp"], here=self.tmp / "nowhere"))
        self.assertTrue(catalog.bundled(offer), "the source tree has Flow")
        with patch.object(catalog, "HERE", self.tmp / "empty"):
            keys = [row.key for row in catalog.entries([], lambda _: False) if not row.installed]
        self.assertNotIn("flow", keys)
        self.assertIn("gimp", keys)


class InCI(unittest.TestCase):
    def test_the_window_is_tried_and_photographed(self):
        """flow_probe runs in the Wayland desktop test, with pictures light, dark and narrow."""
        session = (ROOT / "tests/gui.sh").read_text()
        self.assertIn("python3 -B tests/flow_probe.py", session)
        probe = (ROOT / "tests/flow_probe.py").read_text()
        for name in ("flow", "flow-morkt", "flow-smalt"):
            self.assertIn(f'frame("{name}")', probe)
        workflow = (ROOT / ".github/workflows/gui.yml").read_text()
        self.assertIn("gcc libc6-dev libsdl2-2.0-0", workflow)
        self.assertIn("'packaging/flow/**'", workflow)


class Style(unittest.TestCase):
    def test_flow_is_linted_and_written_one_statement_per_line(self):
        self.assertIn("ruff check --select F,E9,B904 desktop tests packaging/flow", (ROOT / "Makefile").read_text())
        import tokenize
        for name in ("main.py", "core.py", "gui.py"):
            with open(ROOT / "packaging/flow" / name, "rb") as source:
                semicolons = [t.start[0] for t in tokenize.tokenize(source.readline)
                              if t.type == tokenize.OP and t.string == ";"]
            self.assertEqual(semicolons, [], name)
        self.assertNotIn("Qt", (ROOT / "packaging/flow/main.py").read_text())  # The window is GTK.


class Quiet(unittest.TestCase):
    """Light on an old computer: paused, the audio thread waits instead of waking 50 times a second."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        place = Path(tmp.name) / "flow"
        D["build_flow"](place)
        self.core = runpy.run_path(str(place / "core.py"))

    def test_paused_it_sleeps_until_played_or_closed(self):
        import threading
        import time as real
        naps = []

        class Clock:
            @staticmethod
            def sleep(seconds):
                naps.append(seconds)
                real.sleep(seconds)

        sent = threading.Event()

        class Device:
            def __init__(self):
                self.closed = False

            def queued(self):
                return 0

            def put(self, buf):
                sent.set()

            def close(self):
                self.closed = True

        Player = self.core["Player"]
        with patch.dict(Player.worker.__globals__, time=Clock, Device=Device):
            player = Player(self.core["preset"](0, 7))
            real.sleep(.3)
            self.assertEqual(naps, [], "no wake-ups before anything plays")
            player.playing = True
            self.assertTrue(sent.wait(2), "playing wakes it at once")
            player.playing = False
            real.sleep(.4)
            quiet = len(naps)
            real.sleep(.3)
            self.assertEqual(len(naps), quiet, "paused again: no more wake-ups")
            player.close()
            self.assertFalse(player.thread.is_alive())

    def test_the_size_of_a_wav_file(self):
        self.assertEqual(self.core["wav_bytes"](60), 44 + 60 * 48000 * 4)
        self.assertGreater(self.core["wav_bytes"](240 * 60), 2.7e9)  # Close to 3 GB: said in the dialog.
