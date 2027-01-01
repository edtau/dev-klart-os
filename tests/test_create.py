"""Pictures and music on the computer (desktop/create.py): fetched whole and checked, asked for in words,
made by an engine that can be stopped, and kept where the person has pictures and music."""
from dataclasses import replace
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import zipfile

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import create  # noqa: E402
import lang  # noqa: E402

ENGINE = """#!/usr/bin/python3
import os, sys, time
args = sys.argv
folder = os.getcwd()
if "FEL" in " ".join(args): print("[E] alloc of buffer failed"); sys.exit(1)
if "ILLA" in " ".join(args): os.kill(os.getpid(), 4)
if "KORT" in " ".join(args) and os.environ.get("GGML_VK_VISIBLE_DEVICES") is None: print("ggml_vulkan: Found 1 Vulkan devices:"); print("ggml_vulkan: Device memory allocation failed"); sys.exit(1)
steps = int(args[args.index("--steps") + 1])
for n in range(1, steps + 1):
    sys.stdout.write(f"\\r  |====>    | {n}/{steps} - 0.05s/it"); sys.stdout.flush()
    open("steg.png", "wb").write(b"steg")
    time.sleep(3 if "LÄNGE" in " ".join(args) else .03)
print()
open(args[args.index("-o") + 1], "wb").write(b"PNG" + args[args.index("-p") + 1].encode())
"""


def packed(kind, files):
    out = io.BytesIO()
    if kind == "zip":
        with zipfile.ZipFile(out, "w") as archive:
            for name, text in files.items():
                archive.writestr(name, text)
    else:
        with tarfile.open(fileobj=out, mode="w:xz") as archive:
            for name, text in files.items():
                item = tarfile.TarInfo(name)
                item.size, item.mode = len(text), 0o644
                archive.addfile(item, io.BytesIO(text.encode()))
    return out.getvalue()


class Shop:
    """The internet: a file at each address, from the byte asked for. It can lose the connection."""

    def __init__(self, files, lost=()):
        self.files, self.lost, self.asked = files, list(lost), []

    def __call__(self, request, timeout):
        start = int((request.get_header("Range") or "bytes=0-").removeprefix("bytes=").rstrip("-"))
        self.asked.append((request.full_url, start))
        if request.full_url not in self.files:
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)
        data = self.files[request.full_url][start:]
        if self.lost:
            data = data[:self.lost.pop(0)]
        answer = io.BytesIO(data)
        answer.status = 206 if start else 200
        return answer


class Home(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        env = {"HOME": folder.name, **{f"XDG_{name}_HOME": str(self.home / name.lower()) for name in ("DATA", "STATE", "CONFIG", "CACHE")}}
        patcher = patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def picture(self):
        """The picture kind with small files, and a shop that has them."""
        engine = packed("zip", {"sd-cli": ENGINE, "libggml.so": "x"})
        files = {"motor": engine, "a.gguf": b"a" * 5000, "b.gguf": b"b" * 3000, "c.safetensors": b"c" * 100}
        kind = replace(create.PICTURE, files=tuple(
            create.File(name, "https://x/" + name, len(data), hashlib.sha256(data).hexdigest(), name == "motor")
            for name, data in files.items()))
        self.addCleanup(patch.stopall)
        patch.object(create, "PICTURE", kind).start()
        return kind, Shop({"https://x/" + name: data for name, data in files.items()})


class Fetched(Home):
    def test_every_file_is_checked_and_the_engine_can_run(self):
        kind, shop = self.picture()
        seen = []
        self.assertFalse(create.here(kind))
        self.assertTrue(create.fetch(kind, lambda done, total: seen.append((done, total)), opener=shop))
        self.assertTrue(create.here(kind))
        self.assertTrue(os.access(create.place(kind, "motor") / "sd-cli", os.X_OK))
        self.assertEqual(seen[-1], (sum(file.size for file in kind.files),) * 2)
        self.assertEqual(sorted(path.name for path in create.place(kind).iterdir()),
                         ["a.gguf", "b.gguf", "c.safetensors", "klart.json", "motor"], "no archive and no half file is left")
        before = len(shop.asked)
        create.fetch(kind, opener=shop)
        self.assertEqual(len(shop.asked), before, "what is there is not fetched again")
        create.remove(kind)
        self.assertFalse(create.here(kind) or create.place(kind).exists())

    def test_it_goes_on_from_where_it_was_stopped(self):
        kind, shop = self.picture()
        with patch.object(create, "PIECE", 1000):
            count = []
            self.assertIs(create.fetch(kind, cancelled=lambda: count.append(1) or len(count) > 3, opener=shop), False)
            self.assertFalse(create.here(kind))
            self.assertTrue(create.fetch(kind, opener=shop))
        self.assertTrue(any(start > 0 for _url, start in shop.asked), shop.asked)
        self.assertTrue(create.here(kind))

    def test_a_lost_connection_is_tried_again_and_a_missing_file_is_said(self):
        kind, shop = self.picture()
        shop.lost = [400, 700]
        self.assertTrue(create.fetch(kind, opener=shop, pause=lambda _s: None))
        create.remove(kind)
        shop.files.pop("https://x/b.gguf")
        with self.assertRaisesRegex(create.Trouble, "Hämtningen avbröts"):
            create.fetch(kind, opener=shop, pause=lambda _s: None)

    def test_another_file_than_the_one_tried_is_thrown_away(self):
        kind, shop = self.picture()
        shop.files["https://x/b.gguf"] = b"B" * 3000
        with self.assertRaisesRegex(create.Trouble, "inte den KLART har provat"):
            create.fetch(kind, opener=shop)
        self.assertFalse((create.place(kind, "b.gguf")).exists() or create.place(kind, "b.gguf.del").exists())
        self.assertFalse(create.here(kind))

    def test_the_music_engine_comes_in_another_kind_of_archive(self):
        archive = self.home / "m.tar.xz"
        archive.write_bytes(packed("tar", {"./ace-lm": "#!/bin/sh\n", "./libggml.so.1": "x"}))
        create.unpack(archive, self.home / "motor")
        self.assertTrue(os.access(self.home / "motor/ace-lm", os.X_OK))
        bad = self.home / "bad.tar.xz"
        bad.write_bytes(packed("tar", {"../ute": "x"}))
        with self.assertRaises((tarfile.TarError, OSError)):
            create.unpack(bad, self.home / "motor2")
        self.assertFalse((self.home / "ute").exists() or (self.home / "motor2").exists())

    def test_a_folder_of_ones_own_can_have_the_files(self):
        kind, shop = self.picture()
        shelf = self.home / "hylla"
        shelf.mkdir()
        for url, data in shop.files.items():
            (shelf / url.rsplit("/", 1)[-1]).write_bytes(data)
        with patch.dict(os.environ, KLART_SKAPA_HYLLA=str(shelf)):
            self.assertTrue(create.fetch(kind))
        self.assertTrue(create.here(kind))

    def test_a_full_disk_is_said_before_anything_is_fetched(self):
        kind, shop = self.picture()
        with patch.object(create.shutil, "disk_usage", return_value=type("Disk", (), {"free": 10 ** 8})()):
            with self.assertRaisesRegex(create.Trouble, "för lite plats"):
                create.fetch(kind, opener=shop)
        self.assertEqual(shop.asked, [])

    def test_what_is_really_fetched_is_pinned(self):
        for kind in create.KINDS.values():
            for file in kind.files:
                self.assertTrue(file.url.startswith("https://") and file.size > 1_000_000, file)
                self.assertRegex(file.sha256, r"^[0-9a-f]{64}$", file.name)
                if "huggingface.co" in file.url:
                    self.assertRegex(file.url, r"/resolve/[0-9a-f]{40}/", "a revision, not whatever is newest")
        self.assertEqual((create.PICTURE.size, create.MUSIC.size), (5.2, 3.3))


class AskedFor(Home):
    def test_the_shape_and_the_length_are_said_in_words(self):
        for text, size, left in (
                ("en katt", (512, 512), "en katt"), ("en katt, liggande", (688, 384), "en katt"),
                ("a cat, portrait format", (384, 688), "a cat"), ("stor bild, en katt", (768, 768), "en katt"),
                ("en katt, stående, högupplöst", (576, 1024), "en katt"), ("en katt, liggande, akvarell", (688, 384), "en katt, akvarell"),
                ("en katt liggande på en soffa", (512, 512), "en katt liggande på en soffa"),
                ("en stor hund, glad", (512, 512), "en stor hund, glad")):
            self.assertEqual(create.shape(text), (size, left), text)
            self.assertFalse(any(side % 16 for side in size))
        asked = create.ask(create.MUSIC, "lugn gitarr, 45 sekunder", seed=1)
        self.assertEqual((asked.size, asked.about, asked.text), (45, "lugn gitarr", "lugn gitarr, 45 sekunder"))
        for text, seconds in (("lugn gitarr", 30), ("lugn gitarr, 2 minuter", 120), ("en minut piano", 60), ("piano, 45 s", 45),
                              ("en halv minut", 30), ("half a minute of jazz", 30), ("1,5 minuter", 90), ("jazz, one minute", 60),
                              ("90 minuter", 240), ("2 sekunder", 10), ("80-talspop med 3 gitarrer", 30)):
            self.assertEqual(create.span(text), seconds, text)

    def test_words_after_an_empty_line_are_sung(self):
        self.assertEqual(create.song("glad visa\n\nHej hej\nsommaren är här"), ("glad visa", "Hej hej\nsommaren är här"))
        self.assertEqual(create.song("glad visa. Text: Hej hej"), ("glad visa.", "Hej hej"))
        self.assertEqual(create.song("glad visa"), ("glad visa", None))

    def test_a_file_is_called_what_was_asked_for(self):
        self.assertEqual(create.file_name("en röd stuga vid en svensk sjö i gryningen, lätt dimma"), "En röd stuga vid en svensk sjö")
        self.assertEqual(create.file_name("../../etc/passwd"), "Etc passwd")
        self.assertEqual(create.file_name("???"), "Utan namn")
        self.assertEqual(create.file_name("glad visa\n\nhemlig text"), "Glad visa")
        self.assertEqual(create.file_name("lugn gitarr och mjukt piano, 40 sekunder"), "Lugn gitarr och mjukt piano")
        self.assertEqual(create.file_name("en katt, liggande"), "En katt")

    def test_they_are_kept_where_the_person_has_them(self):
        self.assertEqual(create.shelf(create.PICTURE), self.home / "Bilder/Gjort med AI")
        (self.home / "config").mkdir()
        (self.home / "config/user-dirs.dirs").write_text('XDG_PICTURES_DIR="$HOME/Pictures"\nXDG_MUSIC_DIR="$HOME/"\n')
        self.assertEqual(create.shelf(create.PICTURE), self.home / "Pictures/Gjort med AI")
        self.assertEqual(create.shelf(create.MUSIC), self.home / "Musik/Gjort med AI")

    def test_swedish_words_go_as_english_ones_when_someone_can_translate(self):
        said = []

        def chat(messages):
            said.append(messages[-1]["content"])
            return ' "A cat in a window, watercolour."\n'
        self.assertEqual(create.english("en katt i ett fönster, akvarell", chat, create.PICTURE), "A cat in a window, watercolour.")
        self.assertEqual(create.english("a dog on a beach", chat, create.PICTURE), "a dog on a beach")
        self.assertEqual(said, ["en katt i ett fönster, akvarell →"], "English is not asked about")
        for answer in ("", "Här är din översättning: en katt i ett fönster på svenska", "word " * 200):
            self.assertEqual(create.english("en katt", lambda _m, a=answer: a, create.MUSIC), "en katt", answer[:30])

        def broken(_messages):
            raise OSError("no Ollama")
        self.assertEqual(create.english("en katt", broken, create.PICTURE), "en katt")


class Time(Home):
    def test_a_guess_from_the_processor_and_then_what_it_really_took(self):
        self.assertAlmostEqual(create.estimate(create.PICTURE, count=2), 431, delta=60, msg="measured: 431 s on two cores")
        self.assertAlmostEqual(create.estimate(create.MUSIC, count=2), 120, delta=40)
        self.assertGreater(create.estimate(create.PICTURE, False, count=8), create.estimate(create.PICTURE, True, count=8))
        self.assertFalse(create.measured(create.PICTURE))
        create.remember(create.PICTURE, 90, create.amount(create.PICTURE))
        self.assertTrue(create.measured(create.PICTURE))
        self.assertAlmostEqual(create.estimate(create.PICTURE, count=2), 90, delta=1)
        self.assertAlmostEqual(create.estimate(create.PICTURE, size=(768, 768)), 90 * 2.25, delta=1)

    def test_a_slow_computer_takes_two_steps_and_a_quick_one_four(self):
        self.assertEqual(create.steps_for(count=8), 4)
        self.assertEqual(create.steps_for(count=2), 2)

    def test_the_cores_are_counted_and_not_the_threads(self):
        text = "".join(f"processor : {n}\nphysical id\t: 0\nsiblings : 8\ncore id\t\t: {n % 4}\n\n" for n in range(8))
        (self.home / "cpuinfo").write_text(text)
        self.assertEqual(create.cores(self.home / "cpuinfo", 8), 4)
        self.assertEqual(create.cores(self.home / "missing", 8), 4)

    def test_a_time_is_said_as_a_person_does(self):
        for seconds, words in ((25, "en halv minut"), (70, "en minut"), (130, "2 minuter"), (431, "7 minuter"), (13 * 60, "15 minuter"),
                               (31 * 60, "en halvtimme"), (55 * 60, "en timme"), (3 * 3600, "3 timmar")):
            self.assertEqual(create.said(seconds), words, seconds)
        self.assertRegex(create.pace_text(create.MUSIC), r"^Ungefär .+ för 30 sekunder musik här\.$")


class Made(Home):
    def setUp(self):
        super().setUp()
        self.kind, shop = self.picture()
        create.fetch(self.kind, opener=shop)

    def test_a_picture_with_its_steps_and_its_name(self):
        parts, looks = [], []
        asked = create.ask(self.kind, "en röd stuga", seed=7)
        asked.about = "a red cottage"
        path = create.make(asked, lambda part, left: parts.append((part, left)), seen=lambda look: looks.append(look.read_bytes()))
        self.assertEqual(path, self.home / "Bilder/Gjort med AI/En röd stuga.png")
        self.assertEqual(path.read_bytes(), b"PNG a red cottage")
        self.assertEqual(parts[0][0], 0)
        self.assertEqual(parts[-1], (1, 0))
        self.assertEqual([part for part, _left in parts], sorted(part for part, _left in parts), "it never goes back")
        self.assertEqual(set(looks), {b"steg"}, "the picture is seen as it grows")
        self.assertTrue(create.measured(self.kind))
        self.assertEqual(create.make(create.ask(self.kind, "en röd stuga")).name, "En röd stuga 2.png")

    def test_stopped_at_once_and_nothing_is_left(self):
        stop = []
        asked = create.ask(self.kind, "LÄNGE")
        self.assertIsNone(create.make(asked, lambda part, _left: part and stop.append(1), lambda: bool(stop)))
        self.assertFalse(create.shelf(self.kind).exists())
        self.assertFalse(list(Path(tempfile.gettempdir()).glob("klart-skapa-*")))
        self.assertFalse(create.measured(self.kind), "a stopped one says nothing of the time")

    def test_why_it_ended_is_said_and_what_the_engine_said_is_kept(self):
        with self.assertRaisesRegex(create.Trouble, "Minnet tog slut"):
            create.make(create.ask(self.kind, "FEL"))
        self.assertIn("alloc of buffer failed", create.log_file().read_text())
        with self.assertRaisesRegex(create.Trouble, "den här processorn"):
            create.make(create.ask(self.kind, "ILLA"))

    def test_a_graphics_card_that_cannot_is_left_alone_the_next_time(self):
        self.assertTrue(create.make(create.ask(self.kind, "KORT")).exists())
        self.assertIs(create.timed()["gpu_rita"], False)
        calls = []
        create.make(create.ask(self.kind, "KORT"), runner=lambda *a: calls.append(a[4]) or create.run(*a))
        self.assertEqual(calls, [False])

    def test_with_too_little_memory_left_it_does_not_begin(self):
        (self.home / "meminfo").write_text("MemTotal: 8000000 kB\nMemAvailable:    2000000 kB\n")
        self.assertAlmostEqual(create.available(self.home / "meminfo"), 2.048)
        with patch.object(create, "available", return_value=2.0), self.assertRaisesRegex(create.Trouble, "4,6 GB ledigt minne"):
            create.make(create.ask(self.kind, "en katt"))

    def test_the_engine_gives_way_and_goes_first_when_memory_runs_out(self):
        code = (ROOT / "desktop/create.py").read_text()
        self.assertIn('["nice", "-n", "10"', code)
        self.assertIn("oom_score_adj", code)

    def test_the_prompt_is_never_an_option(self):
        command = create.commands(create.ask(self.kind, "--steps 99"), self.home)[0][0]
        self.assertEqual(command[command.index("-p") + 1], " --steps 99")

    def test_swedish_that_no_one_translated_is_said_to_be_swedish(self):
        """Of "en katt i ett fönster" it painted the window without the cat, until it was told the language."""
        command = create.commands(create.ask(self.kind, "en katt i ett fönster"), self.home)[0][0]
        self.assertEqual(command[command.index("-p") + 1], "A picture of this, described in Swedish: en katt i ett fönster")

    def test_a_picture_does_not_give_away_whose_computer_it_is(self):
        """The engine writes the way to its models, /home/NAME/…, into every picture."""
        import zlib

        def chunk(kind, body):
            return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")
        path = self.home / "a.png"
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", b"1" * 13) + chunk(b"tEXt", b"parameters\0/home/anna/x")
                         + chunk(b"iTXt", b"dgl\0\0\0\0\0/home/anna/x") + chunk(b"IDAT", b"bild") + chunk(b"IEND", b""))
        create.describe(path, "FLUX.2 klein")
        data = path.read_bytes()
        self.assertNotIn(b"anna", data)
        for part in (b"IHDR", b"IDATbild", b"IEND", b"KLART OS, FLUX.2 klein", b"Made with AI"):
            self.assertIn(part, data)
        other = self.home / "b.png"
        other.write_bytes(b"something else")
        create.describe(other, "y")
        self.assertEqual(other.read_bytes(), b"something else")

    def test_no_photo_can_be_given(self):
        """Pictures are made from words. Someone's photo is not something the engine is ever handed."""
        command = [str(part) for part in create.commands(create.ask(self.kind, "en katt"), self.home)[0][0]]
        self.assertFalse({"-i", "-r", "--init-img", "--ref-image", "--mask"} & set(command))


class Tune(Home):
    FRAME = b"\xff\xfb\x94\x00" + b"\0" * 380  # 128 kbit/s, 48 kHz: 24 ms in 384 bytes.

    def test_the_request_says_what_is_sung_and_in_which_language(self):
        create.commands(create.ask(create.MUSIC, "glad visa, en minut\n\nHej hej sommaren är här", seed=3), self.home)
        wanted = json.loads((self.home / "a.json").read_text())
        self.assertEqual((wanted["duration"], wanted["vocal_language"], wanted["seed"]), (60, "sv", 3))
        create.commands(create.ask(create.MUSIC, "calm guitar"), self.home)
        self.assertEqual(json.loads((self.home / "a.json").read_text())["lyrics"], "[Instrumental]")

    def test_the_silence_after_the_last_tone_is_cut_away(self):
        path = self.home / "a.mp3"
        path.write_bytes(self.FRAME * 1250)  # 30 seconds.
        self.assertEqual(len(create.frames(path.read_bytes())), 1250)
        create.trim(path, lambda _path: 20.0)
        self.assertAlmostEqual(len(create.frames(path.read_bytes())) * .024, 21, delta=.1)
        path.write_bytes(self.FRAME * 1250)
        create.trim(path, lambda _path: 28.5)
        self.assertEqual(path.stat().st_size, 384 * 1250, "a second of air is part of the music")
        create.trim(path, lambda _path: None)
        self.assertEqual(path.stat().st_size, 384 * 1250)

    def test_its_name_and_that_an_ai_made_it(self):
        path = self.home / "a.mp3"
        path.write_bytes(self.FRAME * 3)
        create.label(path, "Glad visa", "Gjord med AI")
        data = path.read_bytes()
        self.assertTrue(data.startswith(b"ID3\3"))
        size = sum(byte << shift for byte, shift in zip(data[6:10], (21, 14, 7, 0)))
        self.assertEqual(data[10 + size:], self.FRAME * 3)
        self.assertIn("Glad visa".encode("utf-16-le"), data)

    def test_how_far_a_line_says_it_has_come(self):
        self.assertAlmostEqual(create.part_of("  |=====>     | 2/4 - 99.87s/it", create.PICTURE), .48)
        self.assertAlmostEqual(create.part_of("[DiT] Step 4/8 t=0.833", create.MUSIC), .15)
        self.assertAlmostEqual(create.part_of("  |====>   | 1/2 -  67.99s/it - ETA 01:07\x1b[K", create.PICTURE), .48)
        for line in ("[I] loading 298/398 tensors from qwen.gguf", "  |=====>   | 298/398 - 2.50GB/s"):
            self.assertIsNone(create.part_of(line, create.PICTURE), line)


class InEnglish(unittest.TestCase):
    def test_every_word_has_its_english(self):
        code = (ROOT / "desktop/create.py").read_text()
        texts = json.loads((ROOT / "desktop/en.json").read_text())
        import re
        missing = [text for text in re.findall(r'T\("([^"]+)"', code) if text not in texts]
        missing += [kind.about for kind in create.KINDS.values() if kind.about not in texts]
        self.assertEqual(missing, [])
        lang.use("en")
        try:
            self.assertRegex(create.pace_text(create.PICTURE), r"^About .+ per picture here\.$")
        finally:
            lang.use("sv")


if __name__ == "__main__":
    unittest.main()
