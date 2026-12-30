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
# KLART's helpers that translate one of their arguments, and which: wrapped("…") is label("…").
HELPERS = {"wrapped": 0, "note": 1, "link_row": 0, "app_row": 0, "status_line": 1, "confirm": 3,
           "helper_text": 0}
# GTK setters that show text as given: a fixed Swedish text there is never translated.
SETTERS = {"set_name", "set_tooltip_text", "set_title", "set_placeholder_text", "set_label",
           "TreeViewColumn", "add_button", "append", "append_text", "set_subtitle"}
SWEDISH = re.compile(r"[åäöÅÄÖ]|\b(och|eller|inte|att|med|som|till|från|av|ett|det|du|din|alla|inga|"
                     r"ingen|inget|finns|ska|nu|välj|öppna|stäng|spara|sök|hämta|visa|dölj|ny|nytt|"
                     r"ändra|fel|mapp|mappar|filer|bild|bilder|namn|storlek|bara|avbryt|klar|lägg)\b")
# The windows a person meets first. Their texts must all be in en.json.
COVERED = tuple(sorted(p.name for p in (Path(__file__).resolve().parents[1] / "desktop").glob("*.py")))  # Every module.
NOT_TEXT = re.compile(r"^$|^[a-z_]+$|^KLART OS$|^[\d.]+ · Alfa \d+$|^Alt \+ Tab$|^Super \+ ")


def constants(node):
    """The fixed texts an argument can be: "a", or either side of "a" if x else "b"."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.IfExp):
        return constants(node.body) + constants(node.orelse)
    return []


def name_of(node):
    return node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)


def texts(path):
    """String literals given to a translating call: first argument, and choice options."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.Call):
            continue
        func = name_of(node)
        if func in HELPERS and len(node.args) > HELPERS[func]:
            found.update(constants(node.args[HELPERS[func]]))
        if func not in CALLS:
            continue
        if node.args and not any(k.arg == "raw" for k in node.keywords):
            found.update(constants(node.args[0]))
        if func == "choice" and len(node.args) > 2 and isinstance(node.args[2], ast.Tuple):
            for pair in node.args[2].elts:
                if isinstance(pair, ast.Tuple) and isinstance(pair.elts[1], ast.Constant):
                    found.add(pair.elts[1].value)
    return {t for t in found if not NOT_TEXT.match(t)}


class Catalog(unittest.TestCase):
    def test_every_text_in_the_main_windows_is_translated(self):
        missing = {name: sorted(texts(DESKTOP / name) - EN.keys()) for name in COVERED}
        self.assertEqual({k: v for k, v in missing.items() if v}, {})

    def test_gtk_never_gets_untranslated_swedish(self):
        # Found by tests/lang_probe.py in English: a screen-reader name, a list's column titles
        # and a button label given straight to GTK, so they stayed Swedish.
        found = []
        for path in sorted(DESKTOP.glob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and name_of(node) in SETTERS:
                    # append(id, text) on a drop-down; list.append(x) has one argument.
                    shown = node.args[1:2] if name_of(node) == "append" else node.args
                    for arg in shown:
                        found += [f"{path.name}:{node.lineno} {text}" for text in constants(arg)
                                  if SWEDISH.search(text)]
        self.assertEqual(found, [])

    def test_one_word_for_each_thing(self):
        """KLART says mapp, never katalog (Hem, Mappar, Systemmappar), and Kortkommandon, never
        Snabbkommandon (the page, Super + F1, the side panels). Every text KLART shows is a key in
        en.json, so the keys are where an odd word would show."""
        import re
        odd = re.compile(r"katalog|snabbkommando", re.IGNORECASE)
        self.assertEqual([key for key in EN if odd.search(key)], [])
        settings = (DESKTOP / "settingspage.py").read_text(encoding="utf-8")
        self.assertIn('self.row("Söker i", label("Hela hemmappen", "small"))', settings)
        self.assertIn('section("Kortkommandon")', settings)

    def test_the_language_row_and_the_words_people_misread(self):
        """Språk is in the language in use, like the rest of the window (Language in English), and
        Sök finds it by either word. Datorns hälsa is never written Datoms, as a small print of a
        screenshot can make it look."""
        self.assertEqual(EN["Språk"], "Language")
        settings = (DESKTOP / "settingspage.py").read_text(encoding="utf-8")
        self.assertIn('self.row("Språk", language).words += " språk language"', settings)
        self.assertNotIn("Språk · Language", settings + "".join(EN))
        shipped = [*DESKTOP.glob("*.py"), DESKTOP / "en.json", ROOT / "live/config/includes.chroot/usr/local/bin/klart"]
        self.assertEqual([p.name for p in shipped if "Datoms" in p.read_text(encoding="utf-8")], [])
        self.assertIn("Datorns hälsa", EN)

    def test_commands_in_a_terminal_are_translated_too(self):
        commands = [ROOT / "packaging" / name for name in ("klart-update", "klart-ai", "klart-matning", "klart-spela")]
        commands.append(ROOT / "live/config/includes.chroot/usr/local/bin/klart")
        missing = {path.name: sorted(texts(path) - EN.keys()) for path in commands}
        self.assertEqual({k: v for k, v in missing.items() if v}, {})

    def test_no_swedish_is_built_into_a_text_without_t(self):
        # f"{state}  ·  {count} ord" and "Mata ut " + name stayed Swedish in English.
        english = {w.lower() for v in EN.values() for w in re.findall(r"[A-Za-zÅÄÖåäö]+", v)}
        swedish = {w.lower() for k in EN for w in re.findall(r"[A-Za-zÅÄÖåäö]+", k)
                   if len(w) > 2 and w.lower() not in english} | {"och", "av", "för", "till", "med", "ord"}

        def machine(text):  # Not for people: metrics, the AI's markers, shell, CSS, protocol words.
            return text.startswith(("METRIC", "sammanfatta:")) or "hälsorapport>" in text or "px;" in text \
                or "sed " in text or "-spel." in text
        found = []
        for path in sorted(DESKTOP.glob("*.py")):
            # KLART-hjälpen's Swedish knowledge for the model, and Sök's lines, which are translated part
            # by part when they are shown (entries.items; test_sok_installningar.py finds one that is not).
            if path.name in ("expert.py", "entries.py"):
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                parts = []
                if isinstance(node, ast.JoinedStr):
                    parts = [v.value for v in node.values if isinstance(v, ast.Constant)]
                elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
                    parts = [side.value for side in (node.left, node.right)
                             if isinstance(side, ast.Constant) and isinstance(side.value, str)]
                text = " ".join(parts)
                words = {w.lower() for w in re.findall(r"[A-Za-zÅÄÖåäö]+", text)}
                if words & swedish and not machine(text):
                    found.append(f"{path.name}:{node.lineno} {text[:60]}")
        self.assertEqual(found, [])

    def test_explorers_menus_in_english(self):
        # The right-click menus are tables of (title, action): every title has its English line.
        tree = ast.parse((DESKTOP / "folder.py").read_text(encoding="utf-8"))
        titles = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in ("item_actions", "folder_actions"):
                for tup in ast.walk(node):
                    if isinstance(tup, ast.Tuple) and tup.elts:
                        titles.update(constants(tup.elts[0]))
        self.assertGreater(len(titles), 15)
        self.assertEqual(sorted(t for t in titles if t not in EN), [])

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
        # klart-session asks lang.py, so every language file is a language for the session too.
        self.assertIn('python3 -I -B /usr/share/klart/lang.py "$config/preferences.json"', session)
        self.assertIn('export LANGUAGE="${language:-sv_SE:sv}"', session)
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            for chosen, said in (("en", "en en_GB:en"), ("xx", "sv sv_SE:sv"), ("sv", "sv sv_SE:sv")):
                prefs = Path(tmp) / "preferences.json"
                prefs.write_text(json.dumps({"language": chosen}))
                out = subprocess.run([sys.executable, "-I", "-B", str(DESKTOP / "lang.py"), str(prefs)],
                                     capture_output=True, text=True, check=True).stdout.strip()
                self.assertEqual(out, said)

    def test_the_first_notebook_is_named_in_the_language(self):
        import tempfile
        import notes
        with tempfile.TemporaryDirectory() as tmp:
            lang.use("en")
            page = notes.first_run(Path(tmp))
            self.assertEqual(page.relative_to(tmp).parts, ("My notebook", "General", "Welcome.md"))
            self.assertIn("Everything is saved as you type", page.read_text(encoding="utf-8"))
            self.assertEqual(len(notes.WELCOME_EN.splitlines()), len(notes.WELCOME.splitlines()))

    def test_dialog_buttons_are_klarts_own(self):
        # GTK's Stäng and Avbryt follow the language the program started in, KLART's the setting.
        source = (DESKTOP / "widgets.py").read_text()
        self.assertNotIn("Gtk.ButtonsType.CLOSE", source)
        self.assertNotIn("Gtk.ButtonsType.OK_CANCEL", source)
        self.assertIn("lang.follow_gettext(P[\"language\"])", (DESKTOP / "ui.py").read_text())

    def test_gettext_follows_the_setting(self):
        import os
        before = os.environ.get("LANGUAGE")
        try:
            lang.follow_gettext("en")
            self.assertEqual(os.environ["LANGUAGE"], "en_GB:en")
            lang.follow_gettext("sv")
            self.assertEqual(os.environ["LANGUAGE"], "sv_SE:sv")
        finally:
            if before is None:
                os.environ.pop("LANGUAGE", None)
            else:
                os.environ["LANGUAGE"] = before

    def test_the_installer_speaks_english_too(self):
        # Its steps, as the window shows them while it works, and the language it leaves behind.
        import installer
        plan = installer.Plan(disk="/dev/vda", user="eva", full_name="Eva", password="x", hostname="klart",
                              timezone="Europe/Stockholm", keyboard="us", locale="en_US.UTF-8")
        steps = installer.steps(plan, True)
        self.assertEqual([title for title, _share, _actions in steps if title not in EN], [])
        writes = {a[1]: a[2] for _t, _s, actions in steps for a in actions if isinstance(a, tuple) and a[0] == "write"}
        self.assertEqual(json.loads(writes["/etc/skel/.config/klart/preferences.json"]), {"language": "en"})
        import dataclasses
        swedish = installer.steps(dataclasses.replace(plan, locale="sv_SE.UTF-8"), True)
        self.assertNotIn("/etc/skel/.config/klart/preferences.json",
                         [a[1] for _t, _s, actions in swedish for a in actions if isinstance(a, tuple) and a[0] == "write"])
        session = (ROOT / "live/config/includes.chroot/usr/local/bin/klart-session").read_text()
        self.assertIn("lang_code=sv language=sv_SE:sv", session)

    def test_klart_update_speaks_the_sessions_language(self):
        import runpy
        update = runpy.run_path(str(ROOT / "packaging/klart-update"))
        self.assertEqual(update["language"]({"LANGUAGE": "en_GB:en"}), "en")
        self.assertEqual(update["language"]({"LANGUAGE": "sv_SE:sv", "LANG": "en_US.UTF-8"}), "sv")
        self.assertEqual(update["language"]({}), "sv")
        update["T"].__globals__.update(LANGUAGE="en", SHARE=DESKTOP)
        self.assertEqual(update["T"]("Uppdaterad till {version}", version="1+b2"), "Updated to 1+b2")
        update["T"].__globals__["LANGUAGE"] = "de"  # No German file: the English, never blank.
        self.assertEqual(update["T"]("Uppdaterad till {version}", version="1+b2"), "Updated to 1+b2")
        update["T"].__globals__["LANGUAGE"] = "sv"
        self.assertEqual(update["T"]("Ingen nyare version."), "Ingen nyare version.")

    def test_klart_ai_in_english(self):
        import runpy
        from unittest.mock import patch
        command = runpy.run_path(str(ROOT / "packaging/klart-ai"), init_globals={})
        lines = []
        command["main"].__globals__["preferences"] = lambda: {"language": "en"}
        with patch.dict("os.environ", {"KLART_SHARE": str(DESKTOP)}):
            self.assertEqual(command["main"](["dator"], lines.append), 0)
        self.assertTrue(any(line.startswith("Memory") for line in lines), lines)
        self.assertFalse([line for line in lines if re.search(r"[åäö]|kärnor|Arbetsminne", line)])

    def test_klart_hjalpen_keeps_the_windows_language(self):
        # Its knowledge is Swedish; reading it must not turn an English AI window Swedish.
        import expert
        lang.use("en")
        expert.klart_facts()
        self.assertEqual(lang.current(), "en")
        lines = expert.shown("Hur låser jag skärmen?")
        self.assertTrue(lines.startswith("From KLART's documentation:"), lines)
        self.assertIn("Super + L", lines)
        self.assertNotRegex(lines, r"[åäö]")

    def test_labwc_menus_and_menu_entries_in_english(self):
        menu = (ROOT / "live/config/includes.chroot/etc/xdg/labwc/menu.xml").read_text()
        labels = re.findall(r'label="([^"]+)"', lang.translated_menu(menu))
        self.assertEqual([label for label in labels if re.search(r"[åäöÅÄÖ]", label)], [])
        session = (ROOT / "live/config/includes.chroot/usr/local/bin/klart-session").read_text()
        self.assertIn('XDG_CONFIG_DIRS="/usr/share/klart/$lang_code:', session)
        self.assertNotIn("code=$?", session.split("lang_code")[0])  # Wayfire's exit code is another variable.
        for path in sorted((ROOT / "packaging").glob("*.desktop")):
            entry = path.read_text()
            name = re.search(r"^Name=(.*)$", entry, re.M).group(1)
            if re.search(r"[åäöÅÄÖ]|^Spel|Utforskaren|Spela", name):
                self.assertIn("\nName[en]=", entry, path.name)
            if "\nComment=" in entry:
                self.assertIn("\nComment[en]=", entry, path.name)

    def test_language_is_a_setting(self):
        import runpy
        model = runpy.run_path(str(DESKTOP / "model.py"))
        self.assertEqual(model["DEFAULTS"]["language"], "sv")
        self.assertTrue(model["valid"]("language", "en"))
        self.assertFalse(model["valid"]("language", "de"))


if __name__ == "__main__":
    unittest.main()
