"""KLART in English: every fixed text in the main windows has an English line."""
import ast
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop"
sys.path.insert(0, str(DESKTOP))
import lang  # noqa: E402

EN = json.loads((DESKTOP / "en.json").read_text(encoding="utf-8"))
CALLS = {"T", "label", "button", "message", "row", "toggle", "choice", "section", "item", "say", "app"}
# The windows a person meets first. Their texts must all be in en.json.
COVERED = tuple(sorted(p.name for p in (Path(__file__).resolve().parents[1] / "desktop").glob("*.py")))  # Every module.
NOT_TEXT = re.compile(r"^$|^[a-z_]+$|^KLART OS$|^[\d.]+ · Alfa \d+$|^Alt \+ Tab$|^Super \+ ")


def texts(path):
    """String literals given to a translating call: first argument, and choice options."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.Call):
            continue
        func = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
        if func not in CALLS:
            continue
        if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            if not any(k.arg == "raw" for k in node.keywords):
                found.add(node.args[0].value)
        if func == "choice" and len(node.args) > 2 and isinstance(node.args[2], ast.Tuple):
            for pair in node.args[2].elts:
                if isinstance(pair, ast.Tuple) and isinstance(pair.elts[1], ast.Constant):
                    found.add(pair.elts[1].value)
    return {t for t in found if not NOT_TEXT.match(t)}


class Catalog(unittest.TestCase):
    def test_every_text_in_the_main_windows_is_translated(self):
        missing = {name: sorted(texts(DESKTOP / name) - EN.keys()) for name in COVERED}
        self.assertEqual({k: v for k, v in missing.items() if v}, {})

    def test_fields_match_in_both_languages(self):
        for sv, en in EN.items():
            self.assertEqual(sorted(re.findall(r"\{(\w+)\}", sv)), sorted(re.findall(r"\{(\w+)\}", en)), sv)
            self.assertTrue(en.strip(), sv)

    def test_places_sections_and_settings_programs(self):
        for word in ("Hem", "Dokument", "Bilder", "Hämtade filer", "Musik", "Video", "Skrivbord", "Fönster",
                     "Filer", "Program", "Bildskärm", "Ljud", "Nätverk", "Papperskorg", "Inställningar"):
            self.assertIn(word, EN)


class OneWord(unittest.TestCase):
    """The same thing is written one way, in Swedish and in English: Explorer, Shift, Ctrl + T with
    spaces (as on Kortkommandon), the trash. Found in KLART's own strings and in en.json."""

    def strings(self):
        import io
        import tokenize
        files = sorted(DESKTOP.glob("*.py")) + [ROOT / "live/config/includes.chroot/usr/local/bin/klart",
                                                ROOT / "packaging/klart-ai"]
        for path in files:
            source = path.read_text(encoding="utf-8")
            for token in tokenize.generate_tokens(io.StringIO(source).readline):
                if token.type == tokenize.STRING:
                    yield f"{path.name}:{token.start[0]}", token.string
        for key, value in EN.items():
            yield "en.json key", key
            yield "en.json", value

    def test_keys_are_written_as_on_kortkommandon(self):
        import re
        squeezed = re.compile(r"\b(Ctrl|Super|Alt|Shift)\+\S")
        found = [(where, text[:60]) for where, text in self.strings() if squeezed.search(text) or "Skift" in text]
        self.assertEqual(found, [])

    def test_one_english_word_for_each_place(self):
        import re
        wrong = []
        for key, value in EN.items():
            if "Utforskaren" in key and "Explorer" not in value:
                wrong.append((key, value))  # Utforskaren is Explorer, as its window title.
            if re.search(r"(?<!the )(?<!The )(?<!home )\btrash\b", value):
                wrong.append((key, value))  # "the trash", or Trash as the page's name.
        self.assertEqual(wrong, [])


class Switch(unittest.TestCase):
    def tearDown(self):
        lang.use("sv")

    def test_swedish_is_the_key_and_the_fallback(self):
        lang.use("sv")
        self.assertEqual(lang.T("Hem"), "Hem")
        self.assertEqual(lang.T("{n} objekt", n=3), "3 objekt")
        lang.use("en")
        self.assertEqual(lang.T("Hem"), "Home")
        self.assertEqual(lang.T("{n} objekt", n=3), "3 items")
        self.assertEqual(lang.T("Något som saknas"), "Något som saknas")
        self.assertIsNone(lang.T(None))

    def test_unknown_language_and_broken_catalog(self):
        lang.use("fi")
        self.assertEqual(lang.current(), "sv")
        lang.use("en")
        lang.load(ROOT / "does-not-exist.json")  # Missing or broken: Swedish, never blank.
        self.assertEqual(lang.T("Hem"), "Hem")
        lang.load()
        self.assertEqual(lang.T("Hem"), "Home")

    def test_programs_get_the_language_too(self):
        self.assertEqual(lang.session_environment("en")["LANGUAGE"], "en_GB:en")
        self.assertEqual(lang.session_environment("sv")["LANGUAGE"], "sv_SE:sv")
        session = (ROOT / "live/config/includes.chroot/usr/local/bin/klart-session").read_text()
        self.assertIn('"language": "en"', session)
        self.assertIn("export LANGUAGE=en_GB:en", session)

    def test_language_is_a_setting(self):
        import runpy
        model = runpy.run_path(str(DESKTOP / "model.py"))
        self.assertEqual(model["DEFAULTS"]["language"], "sv")
        self.assertTrue(model["valid"]("language", "en"))
        self.assertFalse(model["valid"]("language", "de"))


if __name__ == "__main__":
    unittest.main()
