"""A new language is one file next to lang.py (docs/SPRAK.md): every part of KLART finds it."""
import json
from pathlib import Path
import re
import runpy
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop"
sys.path.insert(0, str(DESKTOP))
import lang  # noqa: E402

GERMAN = {"#namn": "Deutsch", "#locale": "de_DE.UTF-8", "#gettext": "de_DE:de", "#decimal": ",", "#klocka": ":",
          "Hem": "Startseite", "{n} objekt": "{n} Objekte", "Kontor": "Büro"}


class Files(unittest.TestCase):
    def test_every_language_file_is_complete_and_safe(self):
        """A header with every line, only text, and the same {fields} as the Swedish key."""
        for code, _name in lang.LANGUAGES[1:]:
            data = json.loads((DESKTOP / f"{code}.json").read_text(encoding="utf-8"))
            for key in lang.NEEDED:
                self.assertTrue(isinstance(data.get(key), str) and data[key], (code, key))
            for key, value in data.items():
                self.assertIsInstance(value, str, (code, key))
                if not key.startswith("#"):
                    self.assertEqual(set(re.findall(r"{(\w+)}", key)), set(re.findall(r"{(\w+)}", value)), (code, key))

    def test_swedish_first_then_by_name(self):
        self.assertEqual(lang.LANGUAGES[0], ("sv", "Svenska"))
        self.assertIn(("en", "English"), lang.LANGUAGES)
        self.assertEqual(lang.CODES, tuple(code for code, _ in lang.LANGUAGES))


class ThirdLanguage(unittest.TestCase):
    """A German file, made here: found, used, and missing lines filled from English, then Swedish."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder / "de.json").write_text(json.dumps(GERMAN), encoding="utf-8")
        (self.folder / "xx.json").write_text(json.dumps({"Hem": "?"}), encoding="utf-8")  # No header: not yet.
        (self.folder / "notes.json").write_text("{}", encoding="utf-8")  # Not a language code.
        self.found = lang.available(self.folder)
        lang.load(self.folder / "de.json", code="de")
        self.addCleanup(lambda: (lang._META.pop("de", None), lang._TEXT.pop("de", None), lang.use("sv")))

    def test_found_by_its_file(self):
        self.assertEqual(self.found, (("sv", "Svenska"), ("de", "Deutsch")))

    def test_its_text_then_english_then_swedish(self):
        lang.use("de")
        self.assertEqual(lang.current(), "de")
        self.assertEqual(lang.T("Hem"), "Startseite")
        self.assertEqual(lang.T("{n} objekt", n=3), "3 Objekte")
        self.assertEqual(lang.T("Papperskorg"), "Trash")  # Not translated yet: the English.
        self.assertEqual(lang.T("Något som saknas"), "Något som saknas")

    def test_numbers_times_and_programs(self):
        lang.use("de")
        self.assertEqual(lang.decimal(4.1), "4,1")
        self.assertEqual(lang.clock(7, 0), "07:00")
        self.assertEqual(lang.session_environment("de"), {"LANGUAGE": "de_DE:de"})
        self.assertEqual(lang.pick("Välkommen", "Welcome"), "Welcome")
        menu = '<item label="Kontor · Super + O"/>'
        self.assertEqual(lang.translated_menu(menu, "de"), '<item label="Büro · Super + O"/>')
        self.assertEqual(lang.current(), "de", "the menu is made without changing the language")

    def test_the_store_and_its_categories(self):
        import catalog
        self.assertEqual(catalog.title("office", "de"), "Büro")
        self.assertEqual(catalog.title("internet", "de"), "Internet")
        gimp = catalog.BY_KEY["gimp"]
        self.assertEqual(gimp.text("de"), gimp.en)  # No German line: the English one.
        self.assertEqual(catalog.both("sv", "Hem", "Home"), "Hem")
        self.assertEqual(catalog.both("en", "Hem", "Home"), "Home")
        self.assertEqual(catalog.both("de", "Hem", "Home"), "Startseite")

    def test_unknown_language_is_swedish(self):
        lang.use("xx")
        self.assertEqual(lang.current(), "sv")
        self.assertEqual(lang.session_environment("xx"), {"LANGUAGE": "sv_SE:sv"})


class EveryPart(unittest.TestCase):
    """The parts of KLART that ask which language: none asks for just Swedish or English."""

    def test_no_part_compares_with_en(self):
        asks = []
        for path in [*DESKTOP.glob("*.py"), *(ROOT / "packaging").glob("klart-*"),
                     ROOT / "live/config/includes.chroot/usr/local/bin/klart"]:
            if path.name in ("lang.py", "catalog.py") or path.suffix not in ("", ".py"):
                continue
            for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if re.search(r"""(==|!=)\s*["']en["']|["']en["']\s*(==|!=)""", line):
                    asks.append(f"{path.name}:{n}")
        self.assertEqual(asks, [])

    def test_installer_offers_every_language(self):
        import installer
        self.assertEqual([name for _locale, name in installer.LANGUAGES], [name for _code, name in lang.LANGUAGES])
        self.assertIn(("en_US.UTF-8", "English"), installer.LANGUAGES)

    def test_settings_and_preferences_take_every_language(self):
        model = runpy.run_path(str(DESKTOP / "model.py"))
        self.assertEqual(tuple(model["CHOICES"]["language"]), lang.CODES)

    def test_the_package_has_every_language_and_its_menu(self):
        builder = (ROOT / "scripts/desktop-deb").read_text()
        self.assertIn('for code, _name in lang.LANGUAGES[1:]:', builder)
        self.assertIn('f"usr/share/klart/{code}/labwc/menu.xml"', builder)

    def test_how_to_add_one(self):
        doc = (ROOT / "docs/SPRAK.md").read_text(encoding="utf-8")
        for words in ("#namn", "#locale", "#gettext", "#decimal", "#klocka", "lang_probe.py"):
            self.assertIn(words, doc)


if __name__ == "__main__":
    unittest.main()
