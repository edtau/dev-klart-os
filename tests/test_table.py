"""Samma bord: texts that meet, two folders that become one, and two computers that find each other and talk. The
network is this computer's own (127.0.0.1); nothing goes further. The talking needs Python 3.13, as in Debian 13."""
import os
from pathlib import Path
import random
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import lang  # noqa: E402
import link  # noqa: E402
import meet  # noqa: E402
import rings  # noqa: E402
import table  # noqa: E402

PAGE = "Hon gick uppför trappan. Däruppe luktade det fotogen.\n\nLoggboken låg uppslagen. Hon läste den stående.\n"


class Texts(unittest.TestCase):
    def test_both_are_kept(self):
        for mine, theirs, both in (
                (PAGE + "Ny här.\n", PAGE.replace(" Hon läste den stående.", ""), PAGE.replace(" Hon läste den stående.", "") + "Ny här.\n"),
                (PAGE.replace("fotogen", "fotogen och kall sten"), PAGE.replace("Däruppe", "Där uppe"), PAGE.replace("fotogen", "fotogen och kall sten").replace("Däruppe", "Där uppe")),
                (PAGE, PAGE + "Slut.", PAGE + "Slut.")):
            self.assertEqual(meet.merge(PAGE, mine, theirs), (both, []))

    def test_both_wrote_on_at_the_end(self):
        text = "Loggboken låg uppslagen."
        self.assertEqual(meet.merge(text, text + " Hon läste.", text + " Han kom."), (text + " Han kom. Hon läste.", []))

    def test_the_same_word_of_the_same_sentence(self):
        """What the vision left open: the latest stands, and the other is told of."""
        one, two = PAGE.replace("fotogen", "tjära"), PAGE.replace("fotogen", "olja")
        self.assertEqual(meet.merge(PAGE, one, two, True), (one, ["Däruppe luktade det olja."]))
        self.assertEqual(meet.merge(PAGE, one, two, False), (two, ["Däruppe luktade det tjära."]))

    def test_any_order_gives_the_same_and_nothing_is_lost(self):
        dice = random.Random(8)
        parts = ["Ett. ", "Två. ", "Tre! ", "Fyra? ", "\n", "\n\n", "Hon gick hem. ", "Båten låg kvar. ", "x "]

        def change(text):
            units = meet.units(text)
            for _ in range(dice.randint(0, 4)):
                at, what = dice.randint(0, len(units)), dice.random()
                if what < .4:
                    units.insert(at, dice.choice(parts))
                elif units:
                    at = min(at, len(units) - 1)
                    units[at] = "" if what < .7 else units[at].replace("e", "ä", 1) + "z"
            return "".join(units)
        for _ in range(3000):
            base = "".join(dice.choice(parts) for _ in range(dice.randint(0, 12)))
            one, two = change(base), change(base)
            text, lost = meet.merge(base, one, two, True)
            self.assertEqual(meet.merge(base, two, one, False)[0], text)
            for word in meet.WORD.findall(one + " " + two):
                self.assertTrue(word.isspace() or word in base or word in text or any(word in gone for gone in lost), (base, one, two, text, lost))
            turned = one
            for start, end, new in meet.edits(one, text):
                turned = turned[:start] + new + turned[end:]
            self.assertEqual(turned, text)

    def test_a_long_chapter_is_quick(self):
        text = "".join(f"Mening nummer {n} handlar om båten. " + ("\n\n" if n % 7 == 0 else "") for n in range(6000))
        started = time.perf_counter()
        meet.merge(text, text + "Ny.", text.replace("nummer 300 ", "nummer trehundra "))
        self.assertLess(time.perf_counter() - started, 1)

    def test_the_cursor_follows_its_sentence(self):
        new = "Först. " + PAGE
        self.assertEqual(new[meet.moved(PAGE.index("Logg"), meet.edits(PAGE, new)):][:4], "Logg")


class Side(table.Folder):
    """A folder that can also be the other one, without a network."""

    def trash(self, path):
        gone = self.base.parent / (self.name + " papperskorg")
        gone.mkdir(exist_ok=True)
        os.replace(path, gone / path.name)

    def listing_and_clock(self):
        return self.listing(), 0

    def agreed(self, files):
        self.met.keep(files, self.read)


class Meeting(unittest.TestCase):
    def setUp(self):
        lang.use("sv")
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.desk, self.lap = (Side(self.work / name / "Anteckningar", name) for name in ("skrivbordet", "laptopen"))
        for one in (self.desk, self.lap):
            one.base.mkdir(parents=True)
            one.met = table.Agreed(self.work / one.name / "mote")
        self.write(self.desk, "Romanen/Kapitel/Kapitel 14.md", PAGE)
        self.write(self.desk, "Romanen/Bilder/karta.png", b"\x89PNG karta")
        self.meet()

    def write(self, side, name, data):
        path = side.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        os.utime(path, (time.time(), time.time() + self.clock()))

    ticks = 0

    def clock(self):
        self.ticks += 1
        return self.ticks

    def text(self, side, name="Romanen/Kapitel/Kapitel 14.md"):
        return (side.base / name).read_text()

    def meet(self, leads=None):
        here, there = (self.desk, self.lap) if leads is not self.lap else (self.lap, self.desk)
        return table.together(here, there, here.met, there.name)

    def same(self):
        one, two = ({name: value for name, (value, _when) in side.listing().items()} for side in (self.desk, self.lap))
        self.assertEqual(one, two)
        return one

    def test_everything_is_on_both(self):
        self.assertEqual(len(self.same()), 2)
        self.assertEqual(self.meet(), 0)

    def test_what_one_writes_the_other_has(self):
        self.write(self.lap, "Romanen/Kapitel/Kapitel 14.md", PAGE + "Då tände hon fyren.\n")
        self.meet()
        self.assertTrue(self.text(self.desk).endswith("Då tände hon fyren.\n"))
        self.same()

    def test_apart_and_together_again(self):
        self.write(self.desk, "Romanen/Kapitel/Kapitel 14.md", PAGE.replace("fotogen", "fotogen och kall sten"))
        self.write(self.lap, "Romanen/Kapitel/Kapitel 14.md", PAGE + "Då tände hon fyren.\n")
        self.meet(self.lap)
        self.assertEqual(self.text(self.desk), PAGE.replace("fotogen", "fotogen och kall sten") + "Då tände hon fyren.\n")
        self.same()

    def test_the_same_sentence_the_other_is_a_layer_under_it(self):
        self.write(self.desk, "Romanen/Kapitel/Kapitel 14.md", PAGE.replace("fotogen", "tjära"))
        self.write(self.lap, "Romanen/Kapitel/Kapitel 14.md", PAGE.replace("fotogen", "olja"))
        self.meet()
        for side in (self.desk, self.lap):
            self.assertIn("olja", self.text(side))  # Written last.
            layer = rings.read(side.base / "Romanen/Kapitel/Kapitel 14.md")[-1]
            self.assertEqual(layer.name, "det skrivbordet skrev")
            self.assertIn("tjära", layer.text)
        self.same()

    def test_thrown_goes_to_the_bin_and_written_in_is_not_thrown(self):
        (self.desk.base / "Romanen/Kapitel/Kapitel 14.md").unlink()
        self.meet()
        self.assertFalse((self.lap.base / "Romanen/Kapitel/Kapitel 14.md").exists())
        self.assertTrue((self.work / "laptopen/laptopen papperskorg/Kapitel 14.md").exists())
        self.write(self.desk, "Romanen/Kapitel/Två.md", "Två.")
        self.meet()
        (self.desk.base / "Romanen/Kapitel/Två.md").unlink()
        self.write(self.lap, "Romanen/Kapitel/Två.md", "Två, och mer.")
        self.meet()
        self.assertEqual(self.text(self.desk, "Romanen/Kapitel/Två.md"), "Två, och mer.")
        self.same()

    def test_a_new_name_keeps_the_layers(self):
        page = self.lap.base / "Romanen/Kapitel/Kapitel 14.md"
        rings.write(page, [rings.Ring("första utkastet", "Hon gick.")])
        (self.desk.base / "Romanen/Kapitel/Kapitel 14.md").rename(self.desk.base / "Romanen/Kapitel/Fyren.md")
        self.meet()
        self.assertEqual(rings.read(page.with_name("Fyren.md"))[0].name, "första utkastet")
        self.assertFalse(page.exists())
        self.same()

    def test_pictures_that_both_changed_are_both_there(self):
        self.write(self.desk, "Romanen/Bilder/karta.png", b"skrivbordets")
        self.write(self.lap, "Romanen/Bilder/karta.png", b"laptopens")
        self.meet()
        self.assertEqual((self.desk.base / "Romanen/Bilder/karta.png").read_bytes(), b"skrivbordets")
        self.assertEqual((self.desk.base / "Romanen/Bilder/karta (laptopen).png").read_bytes(), b"laptopens")
        self.same()
        self.assertEqual(self.meet(self.lap), 0)

    def test_an_empty_folder_is_no_wish_to_throw(self):
        for name in list(self.desk.listing()):
            (self.desk.base / name).unlink()
        self.meet()
        self.assertEqual(len(self.same()), 2)

    def test_two_that_never_met_lose_nothing(self):
        for side in (self.desk, self.lap):
            side.met = table.Agreed(self.work / side.name / "nytt")
        self.write(self.desk, "Romanen/Kapitel/Kapitel 14.md", PAGE + "Här.\n")
        self.write(self.lap, "Romanen/Kapitel/Kapitel 14.md", "Där. " + PAGE)
        self.meet()
        self.assertEqual(self.text(self.desk), "Där. " + PAGE + "Här.\n")

    def test_what_is_written_meanwhile_is_not_written_over(self):
        self.write(self.lap, "Romanen/Kapitel/Kapitel 14.md", PAGE + "Där.\n")
        listing = self.desk.listing

        def late():
            found = listing()
            self.write(self.desk, "Romanen/Kapitel/Kapitel 14.md", PAGE + "Under tiden.\n")
            return found
        self.desk.listing = late
        self.meet()
        self.assertEqual(self.text(self.desk), PAGE + "Under tiden.\n")
        self.desk.listing = listing
        self.meet()
        self.assertIn("Under tiden.", self.text(self.lap))
        self.assertIn("Där.", self.text(self.desk))
        self.same()

    def test_many_rounds_end_the_same(self):
        dice = random.Random(3)
        names = [f"Romanen/Kapitel/Sida {n}.md" for n in range(5)]
        for _ in range(60):
            for side in (self.desk, self.lap):
                for name in names:
                    path, what = side.base / name, dice.random()
                    if what < .25:
                        old = path.read_text() if path.exists() else ""
                        self.write(side, name, old + f"Mening {dice.randint(1, 99)}. ")
                    elif what < .32 and path.exists():
                        path.unlink()
            self.meet(dice.choice((self.desk, self.lap)))
            self.same()
            self.assertEqual(self.meet(), 0)

    def test_names_that_lead_elsewhere(self):
        for name in ("../ut.md", "/etc/passwd", "a/../../b.md", ".ssh/id.md", "a/.dold.md", "utan avsnitt.md", "a/b.sh", "a/b.desktop", "a\\b.md", "a//b.md", "", None, 3):
            self.assertFalse(table.allowed(name), name)
            if isinstance(name, str):
                with self.assertRaises(ValueError):
                    self.desk.take(name, b"", "")
        outside = self.work / "utanför"
        outside.mkdir()
        (self.desk.base / "Länk").symlink_to(outside)
        with self.assertRaises(ValueError):
            self.desk.take("Länk/sida.md", b"", "")


class Words(unittest.TestCase):
    """What can be heard on the network, and by whom."""

    def test_a_call_says_nothing_to_others(self):
        key, other = os.urandom(32), os.urandom(32)
        data = link.call(link.HERE, 4000, [key], "b")
        self.assertEqual(link.heard(data, [("a", other), ("b", key)]), (link.HERE, 4000, "b"))
        self.assertIsNone(link.heard(data, [("a", other)]))
        self.assertIsNone(link.heard(data, [("c", key)]), "its own call is not the other one's")
        changed = bytearray(data)
        changed[8] ^= 1  # Another port.
        self.assertIsNone(link.heard(bytes(changed), [("b", key)]))
        for bad in (b"", data[:30], data + b"x", b"x" * 5000):
            self.assertIsNone(link.heard(bad, [("b", key)]))

    def test_only_at_home(self):
        for address, mine in (("192.168.1.4", True), ("10.0.0.2", True), ("172.20.1.1", True), ("169.254.3.3", True), ("8.8.8.8", False), ("0.0.0.0", False), ("x", False)):
            self.assertEqual(link.home(address), mine, address)

    def test_the_code(self):
        code = link.new_code()
        self.assertTrue(link.right_form(link.shown(code)))
        self.assertEqual(link.key_of(link.shown(code).lower()), link.key_of(code))
        self.assertNotEqual(link.key_of(code), link.key_of(link.new_code()))
        self.assertFalse(link.right_form("KORT"))

    def test_the_keys_are_for_the_owner_only(self):
        with tempfile.TemporaryDirectory() as folder:
            known = link.Known(Path(folder) / "klart/bord.json")
            known.add("a" * 32, "Lap\ntopen", os.urandom(32))
            self.assertEqual(known.path.stat().st_mode & 0o777, 0o600)
            again = link.Known(known.path)
            self.assertEqual((again.id, again.pairs), (known.id, known.pairs))
            self.assertEqual(again.pairs[0]["name"], "Laptopen")
            again.forget("a" * 32)
            self.assertEqual(link.Known(known.path).pairs, [])


@unittest.skipUnless(link.possible(), "needs Python 3.13")
class Computers(unittest.TestCase):
    """Two tables on one computer, each with its own folder, that call each other on 127.255.255.255."""

    def setUp(self):
        lang.use("sv")
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(("", 0))
            self.port = probe.getsockname()[1]
        self.told = []
        self.desk, self.lap = self.computer("skrivbordet"), self.computer("laptopen")

    def computer(self, name):
        folder = Side(self.work / name / "Anteckningar", name)
        folder.base.mkdir(parents=True)
        made = link.Table(folder, link.Known(self.work / name / "bord.json"), self.work / name / "moten", lambda what, **more: self.told.append((name, what, more)),
                          lambda theirs: self.places.append((name, theirs)) or {"open": "Romanen/Kapitel/Kapitel 14.md", "at": 7}, self.port, 0, lambda: ["127.255.255.255"])
        self.addCleanup(made.stop)
        return made

    places = []

    def wait(self, done, what, seconds=12):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if done():
                return
            time.sleep(.02)
        self.fail(f"{what}: {[(name, what, more) for name, what, more in self.told]} {self.desk.where} {self.lap.where} {self.desk.known.id[:4]} {self.lap.known.id[:4]}")

    def pair(self):
        code = self.desk.show_code()
        self.assertEqual(self.lap.write_code(code), "skrivbordet")
        self.wait(lambda: self.desk.known.pairs and self.lap.known.pairs, "both know each other")
        self.assertEqual(self.desk.known.pairs[0]["key"], self.lap.known.pairs[0]["key"])
        self.assertIsNone(self.desk.code_key, "a code is good once")

    def write(self, side, text, name="Romanen/Kapitel/Kapitel 14.md"):
        path = side.folder.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        side.news(.05)

    def read(self, side, name="Romanen/Kapitel/Kapitel 14.md"):
        path = side.folder.base / name
        return path.read_text() if path.exists() else None

    def test_a_chapter_goes_to_the_kitchen_and_back(self):
        self.write(self.desk, PAGE)
        self.pair()
        self.wait(lambda: self.read(self.lap) == PAGE, "the chapter is on the laptop")
        self.write(self.lap, PAGE + "Då tände hon fyren.\n")
        self.wait(lambda: self.read(self.desk) == PAGE + "Då tände hon fyren.\n", "and what was written in the kitchen on the desk")
        self.write(self.desk, PAGE + "Då tände hon fyren. Det var allt.\n")
        self.wait(lambda: (self.read(self.lap) or "").endswith("allt.\n"), "and back")
        self.wait(lambda: any(theirs for _name, theirs in self.places), "where the other one is")

    def test_away_and_home_again(self):
        self.write(self.desk, PAGE)
        self.pair()
        self.wait(lambda: self.read(self.lap) == PAGE, "there first")
        self.lap.stop()
        time.sleep(.2)
        (self.lap.folder.base / "Romanen/Kapitel/Kapitel 14.md").write_text(PAGE + "Skrivet på tåget.\n")
        self.write(self.desk, PAGE.replace("fotogen", "fotogen och kall sten"))
        time.sleep(.3)
        again = link.Table(self.lap.folder, link.Known(self.lap.known.path), self.lap.state, call_port=self.port, talk_port=0, call_to=lambda: ["127.255.255.255"])
        self.addCleanup(again.stop)
        again.start()
        both = PAGE.replace("fotogen", "fotogen och kall sten") + "Skrivet på tåget.\n"
        self.wait(lambda: self.read(self.desk) == both and self.read(self.lap) == both, "the differences meet")

    def test_a_wrong_code(self):
        self.desk.show_code()
        with self.assertRaisesRegex(OSError, "Ingen dator"):
            self.lap.write_code(link.new_code(), seconds=1)
        with self.assertRaisesRegex(OSError, "tolv"):
            self.lap.write_code("ABC", seconds=1)
        self.assertEqual(self.lap.known.pairs + self.desk.known.pairs, [])

    def test_nobody_is_let_in_without_the_key(self):
        self.write(self.desk, PAGE)
        self.pair()
        self.wait(lambda: self.read(self.lap) == PAGE, "there first")
        for identity, key in ((self.lap.known.id, os.urandom(32)), ("someone", os.urandom(32)), ("code", os.urandom(32)), ("", b"x")):
            with self.subTest(identity=identity), self.assertRaises(OSError):
                line = link.Line(link.connect("127.0.0.1", self.desk.talk_port, identity, key))
                line.ask(do="list")
        made = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # And not without any key at all.
        made.check_hostname, made.verify_mode = False, ssl.CERT_NONE
        with self.assertRaises(OSError):
            made.wrap_socket(socket.create_connection(("127.0.0.1", self.desk.talk_port), timeout=5)).recv(1)

    def test_one_that_shows_a_certificate_instead_is_not_believed(self):
        """Somebody in between that answers in the other computer's place, without the key."""
        if not shutil.which("openssl"):
            self.skipTest("no openssl here")
        cert, key = self.work / "c.pem", self.work / "k.pem"
        made = subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", key, "-out", cert, "-subj", "/CN=x", "-days", "2"],
                              capture_output=True)
        if made.returncode:
            self.skipTest("no openssl here")
        false = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        false.load_cert_chain(cert, key)
        door = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(door.close)

        def serve():
            try:
                false.wrap_socket(door.accept()[0], server_side=True).recv(10)
            except OSError:
                pass
        threading.Thread(target=serve, daemon=True).start()
        with self.assertRaisesRegex(OSError, "did not show"):
            link.connect("127.0.0.1", door.getsockname()[1], "a" * 32, os.urandom(32))

    def test_the_guest_cannot_reach_outside_the_pages(self):
        self.write(self.desk, PAGE)
        self.pair()
        pair = self.desk.known.pairs[0]
        line = link.Line(link.connect("127.0.0.1", self.desk.talk_port, pair["id"], bytes.fromhex(pair["key"])))
        self.addCleanup(line.close)
        for words in ({"do": "read", "name": "../bord.json"}, {"do": "take", "name": "../../ut.md", "was": ""}, {"do": "remove", "name": "/etc/hosts", "was": ""},
                      {"do": "move", "name": "a/b.md", "to": "../x.md", "was": ""}):
            with self.assertRaises(OSError):
                line.ask(b"", **words)
        self.assertFalse((self.work / "skrivbordet/ut.md").exists())
        self.assertIn("Romanen/Kapitel/Kapitel 14.md", line.ask(do="list")[0]["files"])

    def test_forgotten_is_forgotten(self):
        self.write(self.desk, PAGE)
        self.pair()
        self.wait(lambda: self.read(self.lap) == PAGE, "there first")
        self.desk.known.forget(self.lap.known.id)
        self.write(self.lap, PAGE + "Mer.\n")
        time.sleep(.6)
        self.assertEqual(self.read(self.desk), PAGE)

    def test_nothing_is_open_when_there_is_nobody(self):
        self.assertFalse(self.desk.running)
        self.desk.show_code()
        self.assertTrue(self.desk.running)
        port = self.desk.talk_port
        self.desk.hide_code()
        self.assertFalse(self.desk.running)
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", port), timeout=2)
        self.pair()  # And it can be opened again.
        self.desk.known.forget(self.lap.known.id)
        self.desk.rest()
        self.assertFalse(self.desk.running)


if __name__ == "__main__":
    unittest.main()
