"""Local AI: model choice per computer, the Ollama client and the Hugging Face search."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import ai  # noqa: E402
import hf  # noqa: E402


def machine(ram, avx2=True, free=100.0, gpus=()):
    return ai.Hardware(ram, 4, avx2, free, "Test", list(gpus))


class Choice(unittest.TestCase):
    def test_memory_picks_the_tier(self):
        for ram, text, code in ((3.7, "qwen3.5:0.8b", "qwen2.5-coder:0.5b"), (7.6, "qwen3.5:2b", "qwen2.5-coder:1.5b"),
                                (15.5, "qwen3.5:4b", "qwen2.5-coder:3b"), (31.2, "qwen3.5:9b", "qwen2.5-coder:7b"),
                                (62.0, "qwen3.5:9b", "qwen2.5-coder:14b")):
            advice = ai.recommend(machine(ram))
            self.assertEqual((advice.text, advice.code), (text, code), ram)
            self.assertIn(advice.text, ai.SIZES)
            self.assertIn(advice.code, ai.SIZES)

    def test_old_processor_and_full_disk_step_down(self):
        advice = ai.recommend(machine(15.5, avx2=False))
        self.assertEqual(advice.text, "qwen3.5:2b")
        self.assertIn("AVX2", advice.notes[0])
        advice = ai.recommend(machine(15.5, free=3.0))
        self.assertEqual(advice.tier, "Lätt")
        self.assertTrue(any("disk" in n for n in advice.notes))
        self.assertEqual(ai.recommend(machine(1.9, avx2=False, free=0)).tier, "Lätt")

    def test_nvidia_is_mentioned_honestly(self):
        advice = ai.recommend(machine(15.5, gpus=[("NVIDIA", "card0", None)]))
        self.assertTrue(any("Grafikkortet" in n for n in advice.notes))

    def test_user_choice_wins(self):
        advice = ai.recommend(machine(7.6))
        self.assertEqual(ai.model_for("bild", {"ai_text": ""}, advice), "qwen3.5:2b")
        self.assertEqual(ai.model_for("kod", {"ai_code": "qwen2.5-coder:7b"}, advice), "qwen2.5-coder:7b")
        self.assertEqual(ai.model_for("skriva", {}, advice), "qwen3.5:2b")

    def test_reads_this_kind_of_machine(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "proc").mkdir()
            (root / "proc/meminfo").write_text("MemTotal:        7864320 kB\nMemFree: 1 kB\n")
            (root / "proc/cpuinfo").write_text("processor\t: 0\nmodel name\t: AMD FX(tm)-8350  Eight-Core\n"
                                               "flags\t\t: fpu sse avx avx2 fma\n\nprocessor\t: 1\nflags\t: fpu\n")
            card = root / "sys/class/drm/card0/device"
            card.mkdir(parents=True)
            (card / "vendor").write_text("0x1002\n")
            (card / "mem_info_vram_total").write_text(str(2 * 1000 ** 3))
            (root / "sys/class/drm/card0-HDMI-A-1").mkdir()
            hw = ai.read_hardware(root / "proc", root / "sys", root)
        self.assertAlmostEqual(hw.ram_gb, 8.1, places=1)
        self.assertTrue(hw.avx2)
        self.assertEqual(hw.cpu, "AMD FX(tm)-8350 Eight-Core")
        self.assertEqual(hw.gpus, [("AMD", "card0", 2.0)])

    def test_missing_proc_gives_the_smallest_models(self):
        hw = ai.read_hardware(Path("/nonexistent"), Path("/nonexistent"), Path("/nonexistent"))
        self.assertEqual(ai.recommend(hw).tier, "Lätt")

    def test_sizes_read_well_in_swedish(self):
        self.assertEqual(ai.size_text(1.3), "1,3 GB")
        self.assertEqual(ai.size_text(12.4), "12 GB")

    def test_settings_accept_model_names_only(self):
        M = runpy.run_path(str(ROOT / "desktop/model.py"))
        for name in ("", "qwen3.5:2b", "hf.co/bartowski/Llama-3.2-1B-Instruct-GGUF:Q4_K_M"):
            self.assertTrue(M["valid"]("ai_text", name), name)
        for name in ("a b", "../x", "x\0", 3):
            self.assertFalse(M["valid"]("ai_code", name), name)


class Fake(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")

    def send(self, code, lines):
        self.send_response(code)
        self.end_headers()
        for line in lines:
            self.wfile.write(json.dumps(line).encode() + b"\n")

    def do_GET(self):
        if self.path == "/api/version":
            self.send(200, [{"version": "0.40.21"}])
        elif self.path == "/api/tags":
            self.send(200, [{"models": [{"name": "qwen3.5:0.8b", "size": 1300000000}]}])

    def do_POST(self):
        body = self.body()
        Fake.seen.append((self.path, body))
        if self.path == "/api/pull":
            if body["model"] == "saknas:1b":
                self.send(200, [{"status": "pulling manifest"}, {"error": "pull model manifest: file does not exist"}])
            else:
                self.send(200, [{"status": "pulling", "total": 100, "completed": 50},
                                {"status": "pulling", "total": 100, "completed": 100}, {"status": "success"}])
        elif self.path == "/api/chat":
            self.send(200, [{"message": {"content": "Hej"}}, {"message": {"content": " där"}},
                            {"message": {"content": ""}, "done": True}])

    def do_DELETE(self):
        Fake.seen.append((self.path, self.body()))
        self.send(200, [])


class Client(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.client = ai.Ollama(f"http://127.0.0.1:{cls.server.server_port}")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_version_and_models(self):
        self.assertEqual(self.client.version(), "0.40.21")
        self.assertTrue(self.client.has("qwen3.5:0.8b"))
        self.assertFalse(self.client.has("qwen3.5:2b"))

    def test_pull_reports_progress_and_errors(self):
        seen = []
        self.assertTrue(self.client.pull("qwen3.5:2b", lambda d, t, s: seen.append((d, t))))
        self.assertIn((50, 100), seen)
        with self.assertRaises(ai.Unavailable) as err:
            self.client.pull("saknas:1b")
        self.assertIn("does not exist", str(err.exception))

    def test_chat_streams_without_thinking_and_with_pictures(self):
        with tempfile.NamedTemporaryFile(suffix=".png") as picture:
            picture.write(b"\x89PNG")
            picture.flush()
            turns = ai.conversation("bild", [ai.message("bild", "Vad syns?", [picture.name])])
        pieces = []
        self.assertEqual(self.client.chat("qwen3.5:0.8b", turns, pieces.append), "Hej där")
        self.assertEqual(pieces, ["Hej", " där"])
        path, body = Fake.seen[-1]
        self.assertEqual(path, "/api/chat")
        self.assertIs(body["think"], False)
        self.assertEqual(body["messages"][0]["role"], "system")
        self.assertEqual(body["messages"][1]["images"], ["iVBORw=="])

    def test_delete(self):
        self.client.delete("qwen3.5:0.8b")
        self.assertEqual(Fake.seen[-1], ("/api/delete", {"model": "qwen3.5:0.8b"}))

    def test_nothing_listening_is_a_clear_message(self):
        with self.assertRaises(ai.Unavailable):
            ai.Ollama("http://127.0.0.1:9").version()


class Starting(unittest.TestCase):
    def test_service_first_then_the_program(self):
        answers = iter([ai.Unavailable("nej"), ai.Unavailable("nej"), "0.40.21"])
        client = type("C", (), {"version": lambda self: (lambda a: (_ for _ in ()).throw(a) if isinstance(a, Exception) else a)(next(answers))})()
        calls = []
        run = lambda cmd, **kw: (calls.append(cmd), type("R", (), {"returncode": 1})())[1]
        spawn = lambda cmd, **kw: calls.append(cmd)
        with patch("shutil.which", return_value="/usr/bin/ollama"):
            self.assertEqual(ai.start(client, run, spawn, lambda s: None), "0.40.21")
        self.assertEqual(calls, [["systemctl", "--user", "start", "ollama.service"], ["ollama", "serve"]])

    def test_not_installed(self):
        client = ai.Ollama("http://127.0.0.1:9")
        with patch("shutil.which", return_value=None), self.assertRaises(ai.Unavailable) as err:
            ai.start(client)
        self.assertIn("inte installerat", str(err.exception))


class HuggingFace(unittest.TestCase):
    TREE = [{"path": "README.md", "size": 10},
            {"path": "Model-Q8_0.gguf", "size": 3_400_000_000},
            {"path": "Model-Q4_K_M.gguf", "size": 1_900_000_000},
            {"path": "Model-IQ4_XS.gguf", "size": 1_700_000_000},
            {"path": "mmproj-Model-F16.gguf", "size": 600_000_000},
            {"path": "Big-Q4_K_M-00001-of-00002.gguf", "size": 1_000_000_000}]

    def test_quant_names(self):
        for name, quant in (("a-Q4_K_M.gguf", "Q4_K_M"), ("a.IQ4_XS.gguf", "IQ4_XS"), ("a-Q8_0.gguf", "Q8_0"),
                            ("a-q4_0.gguf", "Q4_0"), ("a-F16.gguf", "F16"), ("readme.md", None)):
            self.assertEqual(hf.quant_of(name), quant, name)

    def test_best_quant_that_fits(self):
        self.assertEqual(hf.pick(self.TREE, 4.0), ("Q4_K_M", 1.9))
        self.assertEqual(hf.pick(self.TREE, 1.8), ("IQ4_XS", 1.7))
        self.assertIsNone(hf.pick(self.TREE, 1.0))

    def test_candidates_become_ollama_names(self):
        found = [{"id": "someone/Model-GGUF", "downloads": 5}, {"id": "gated/X", "gated": "auto"}, {"id": "no/tree"}]
        result = hf.candidates(found, {"someone/Model-GGUF": self.TREE, "gated/X": self.TREE}, hf.budget(8.0))
        self.assertEqual(result, [{"name": "hf.co/someone/Model-GGUF:Q4_K_M", "repo": "someone/Model-GGUF",
                                   "size_gb": 1.9, "downloads": 5}])

    def test_urls_send_only_the_search_words(self):
        url = hf.search_url("svenska skriv")
        self.assertTrue(url.startswith("https://huggingface.co/api/models?search=svenska+skriv&filter=gguf"))
        self.assertEqual(hf.files_url("a/b c"), "https://huggingface.co/api/models/a/b%20c/tree/main")

    def test_search_with_a_fake_network(self):
        answers = {hf.search_url("liten", 10): [{"id": "o/m"}], hf.files_url("o/m"): self.TREE}
        opener = lambda req, timeout: io.BytesIO(json.dumps(answers[req.full_url]).encode())
        self.assertEqual(hf.search("liten", 3.5, opener)[0]["name"], "hf.co/o/m:IQ4_XS")


class Command(unittest.TestCase):
    def test_dator_explains_the_choice(self):
        K = runpy.run_path(str(ROOT / "packaging/klart-ai"), init_globals={})
        lines = []
        with patch.dict("os.environ", {"KLART_SHARE": str(ROOT / "desktop")}):
            self.assertEqual(K["main"](["dator"], lines.append), 0)
        self.assertTrue(any(line.startswith("Skriva, bild") for line in lines))
        self.assertEqual(K["main"]([], lines.append), 2)


if __name__ == "__main__":
    unittest.main()


class Display(unittest.TestCase):
    def test_code_fences_become_blocks_without_the_language_line(self):
        text = "Så här:\n```python\nprint(hej())\n```\nKlart."
        self.assertEqual(ai.blocks(text), [(False, "Så här:"), (True, "print(hej())"), (False, "Klart.")])
        self.assertEqual(ai.blocks("```\nprint(1)\n```"), [(True, "print(1)")])
        self.assertEqual(ai.blocks("bara text"), [(False, "bara text")])
        self.assertEqual(ai.blocks("öppen ```py\nx = 1"), [(False, "öppen "), (True, "x = 1")])


class Guide(unittest.TestCase):
    def test_every_mode_is_explained_and_the_model_line_says_what_to_do(self):
        self.assertEqual(set(ai.GUIDE), set(ai.MODES))
        missing = ai.model_status("skriva", "qwen3.5:0.8b", False)
        self.assertIn("Qwen 3.5 minst (1,3 GB)", missing)
        self.assertIn("utan internet", missing)
        self.assertIn("finns på datorn", ai.model_status("kod", "qwen2.5-coder:0.5b", True))
        self.assertIn("kontrollerar", ai.model_status("bild", "qwen3.5:0.8b", None))


class Documents(unittest.TestCase):
    """A document's text goes with the question: text files, Writer, Word and PDF."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def zipped(self, name, member, xml):
        import zipfile
        path = self.dir / name
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(member, xml)
        return path

    def test_text_writer_word_and_pdf(self):
        (self.dir / "a.md").write_text("# Rubrik\n\nÅäö text.\n")
        self.assertEqual(ai.document_text(self.dir / "a.md"), ("# Rubrik\n\nÅäö text.", False))
        odt = self.zipped("b.odt", "content.xml", '<office:document-content><office:body><office:text>'
                          '<text:h>Rubrik</text:h><text:p>Ett<text:tab/>två<text:s text:c="2"/>tre &amp; fyra</text:p>'
                          '<text:p/><text:p>Sist</text:p></office:text></office:body></office:document-content>')
        self.assertEqual(ai.document_text(odt)[0], "Rubrik\nEtt\ttvå  tre & fyra\n\nSist")
        docx = self.zipped("c.docx", "word/document.xml", '<w:document><w:body><w:p><w:r><w:t>Hej</w:t></w:r>'
                           '<w:r><w:tab/><w:t>du</w:t></w:r></w:p><w:p><w:r><w:t>Rad två</w:t></w:r></w:p></w:body></w:document>')
        self.assertEqual(ai.document_text(docx)[0], "Hej\tdu\nRad två")

        class Done:
            returncode, stdout = 0, b"Sida ett\x0cSida tv\xc3\xa5\n"
        seen = []
        pdf = self.dir / "d.pdf"
        pdf.write_bytes(b"%PDF")
        self.assertEqual(ai.document_text(pdf, run=lambda argv, **kw: seen.append(argv) or Done())[0], "Sida ett\nSida två")
        self.assertEqual(seen[0][0], "pdftotext")

    def test_long_documents_are_cut_and_odd_files_refused(self):
        (self.dir / "lång.txt").write_text("x" * 50)
        self.assertEqual(ai.document_text(self.dir / "lång.txt", limit=10), ("x" * 10, True))
        (self.dir / "tom.txt").write_text("  \n")
        for bad in ("tom.txt", "bild.exe", "saknas.txt"):
            if bad == "bild.exe":
                (self.dir / bad).write_bytes(b"MZ")
            with self.assertRaises(ai.DocumentError):
                ai.document_text(self.dir / bad)
        (self.dir / "trasig.docx").write_bytes(b"inte en zip")
        with self.assertRaises(ai.DocumentError):
            ai.document_text(self.dir / "trasig.docx")

    def test_the_question_carries_the_document_but_the_chat_shows_the_name(self):
        turn = ai.message("skriva", "Sammanfatta.", document=("rapport.odt", "Innehåll", True))
        self.assertIn("rapport.odt\n<<<\nInnehåll\n>>>", turn["content"])
        self.assertIn("Bara början", turn["content"])
        self.assertTrue(turn["content"].endswith("Sammanfatta."))
        self.assertEqual(turn["shown"], "Sammanfatta.\n[rapport.odt]")
        sent = ai.conversation("skriva", [turn])
        self.assertEqual(set(sent[1]), {"role", "content"})  # Ollama gets only what it knows.

    def test_a_health_question_starts_its_own_thread_with_its_own_rules(self):
        earlier = [{"role": "user", "content": "Kodordet är BLÅBÄRSPAJ."}, {"role": "assistant", "content": "Ok."}]
        health = ai.message("skriva", "Vad först?", document=("halsorapport.txt", "! Datorn är 97 °C varm.", False))
        health.update(fresh=True, system=ai.HEALTH)
        follow = {"role": "user", "content": "Och sedan?"}
        sent = ai.conversation("skriva", [*earlier, health, {"role": "assistant", "content": "Kyl."}, follow])
        self.assertEqual(sent[0], {"role": "system", "content": ai.HEALTH})
        self.assertNotIn("BLÅBÄRSPAJ", str(sent))
        self.assertEqual([t["content"] for t in sent[2:]], ["Kyl.", "Och sedan?"])
        self.assertIn("Hitta aldrig på knappar", ai.HEALTH)

    def test_the_ai_is_told_in_the_language_of_the_windows(self):
        """Told in Swedish, the smallest models answer an English question in Swedish."""
        import expert
        import lang
        turns = [{"role": "user", "content": "How do I write a good letter?"}]
        for mode, (_title, told) in ai.MODES.items():
            self.assertEqual(ai.conversation(mode, turns)[0]["content"], told)
        lang.use("en")
        try:
            for mode in ("skriva", "samtal", "kod", "bild"):
                self.assertTrue(ai.conversation(mode, turns)[0]["content"].startswith("You "), mode)
                self.assertIn("same language as the question", ai.conversation(mode, turns)[0]["content"], mode)
            self.assertTrue(lang.T(ai.HEALTH).startswith("You ") and lang.T(expert.SYSTEM).startswith("You "))
        finally:
            lang.use("sv")
