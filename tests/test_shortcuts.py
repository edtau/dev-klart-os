"""Kortkommandon: the page lists every key the desktop answers to (Wayfire and Labwc alike), in
both languages; and the AI's fixed actions and ?-questions from the search."""
import json
from pathlib import Path
import re
import runpy
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import ai  # noqa: E402
import aiactions  # noqa: E402
import lang  # noqa: E402
import shortcuts  # noqa: E402
import wayfire  # noqa: E402

RC = (ROOT / "live/config/includes.chroot/etc/xdg/labwc/rc.xml").read_text()
EN = json.loads((ROOT / "desktop/en.json").read_text())


class Shortcuts(unittest.TestCase):
    def test_every_desktop_command_has_its_line(self):
        for name, _key, command in wayfire.COMMANDS:
            if name.startswith("window"):
                continue  # Super + 1 … 9 is one line under Fönster.
            self.assertIn(name, shortcuts.DESKTOP, name)

    def test_labwc_and_wayfire_bind_the_same_klart_commands(self):
        def ours(commands):
            return {command for command in commands if command.startswith("klart ") or " open 1 as 1 " in command}
        labwc = ours(re.findall(r'<action name="Execute" command="([^"]+)"/>', RC))
        self.assertEqual(labwc, ours(command for _n, _k, command in wayfire.COMMANDS))
        # The windows opened all day are asked for straight from the desktop, and klart is the reserve.
        for page in ("terminal", "notes", "ai", "files", "settings", "keys"):
            self.assertIn(wayfire.straight(page), labwc)
            self.assertTrue(wayfire.straight(page).endswith(f" open 1 as 1 {page} 0 || klart {page}'"))
        self.assertIn(f"""<keybind key="W-space"><action name="Execute" command="{wayfire.SEARCH}"/>""", RC)
        self.assertTrue(wayfire.SEARCH.endswith(" || KLART_RESERV=1 klart search'"))  # The key always answers.
        self.assertIn(f"""<keybind key="W-F1"><action name="Execute" command="{wayfire.straight('keys')}"/>""", RC)

    def test_the_laptops_volume_and_light_keys_work_in_both(self):
        labwc = set(re.findall(r'<keybind key="XF86[A-Za-z]+"><action name="Execute" command="([^"]+)"/>', RC))
        self.assertEqual(labwc, {command for _n, _k, command in wayfire.MEDIA})
        self.assertEqual(len(labwc), 6)
        config = wayfire.config(False, None, True)
        for name, key, command in wayfire.MEDIA:
            self.assertRegex(command, r"^sh -c '(wpctl|brightnessctl) ")
            # Then the desktop shows the level, and a desktop that does not answer holds nothing up.
            kind = "light" if "BRIGHTNESS" in key else "mic" if "MIC" in key else "volume"
            self.assertTrue(command.endswith(f" level 1 s {kind} 0'"), command)
            self.assertIn("; busctl --user --timeout=2 call ", command)
            self.assertIn(f"repeatable_binding_{name} = {key}", config)
        self.assertIn("brightnessctl", (ROOT / "live/config/package-lists/klart.list.chroot").read_text().split())
        lang.use("sv")
        self.assertIn(("Ljud- och ljustangenterna", "Volym, ljud av, mikrofon av och ljusstyrka"), shortcuts.sections()[0][1])

    def test_keys_are_written_as_people_say_them(self):
        lang.use("sv")
        self.assertEqual(shortcuts.key_text("<super> KEY_SPACE"), "Super + Mellanslag")
        self.assertEqual(shortcuts.key_text("<super> KEY_T"), "Super + T")
        self.assertEqual(shortcuts.key_text("<alt> <shift> KEY_TAB"), "Alt + Shift + Tab")
        self.assertEqual(shortcuts.key_text("<super> KEY_F1"), "Super + F1")
        first = shortcuts.sections()[0]
        self.assertEqual(first[0], "Skrivbordet")
        self.assertIn(("Super + F1", "Kortkommandon"), first[1])

    def test_keys_written_as_words_follow_the_language(self):
        # "Ctrl + klick" stood in Swedish on the English page: only the words in WORDS are translated.
        parts = {part for _title, rows in shortcuts.SECTIONS for keys, _what in rows or () for part in keys.split(" + ")}
        swedish = {part for part in parts if part.lower() != part.upper() and EN.get(part, part) != part}
        swedish.add("klick")
        for _title, rows in shortcuts.SECTIONS:
            for keys, _what in rows or ():
                if swedish & set(keys.split(" + ")):
                    self.assertIn(keys, shortcuts.WORDS)
        for word in shortcuts.WORDS:
            self.assertIn(word, EN)

    def test_a_section_is_read_without_scrolling(self):
        for title, rows in shortcuts.sections():
            self.assertLessEqual(len(rows), 20, title)  # As gui_probe.py measures in a real window.

    def test_every_line_is_in_english_too(self):
        words = {"Mellanslag", *shortcuts.DESKTOP.values(), *(title for title, _r in shortcuts.SECTIONS)}
        words |= {what for _t, rows in shortcuts.SECTIONS if rows for _k, what in rows}
        self.assertEqual(sorted(w for w in words if w not in EN), [])
        lang.use("en")
        try:
            self.assertEqual(shortcuts.key_text("<super> KEY_SPACE"), "Super + Space")
            self.assertEqual(shortcuts.sections()[0][0], "Desktop")
        finally:
            lang.use("sv")

    def test_the_page_is_reached_from_hem_the_search_and_super_f1(self):
        widgets = (ROOT / "desktop/widgets.py").read_text()
        self.assertIn('("Kortkommandon", "shortcuts")', widgets)  # Foot of every side panel.
        klart = (ROOT / "live/config/includes.chroot/usr/local/bin/klart").read_text()
        self.assertIn('"Kortkommandon": ("klart", "shortcuts"),', (ROOT / "desktop/entries.py").read_text())
        self.assertIn('if action == "shortcuts":\n        action = "keys"', klart)
        explorer = (ROOT / "desktop/explorer.py").read_text()
        self.assertIn('elif kind == "keys":', explorer)
        D = runpy.run_path(str(ROOT / "scripts/desktop-deb"), run_name="klart_desktop_deb")
        for name in ("shortcuts.py", "keyspage.py", "aiactions.py"):
            self.assertIn(name, D["ASSETS"])


class FirstStart(unittest.TestCase):
    def test_the_sheet_comes_once_with_the_keys_and_the_menu(self):
        import welcome
        with tempfile.TemporaryDirectory() as config:
            self.assertTrue(welcome.due(config, {}))
            self.assertFalse(welcome.due(config, {"KLART_WELCOME": "0"}))
            welcome.seen(config)
            self.assertFalse(welcome.due(config, {}))
        lang.use("sv")
        self.assertEqual([keys for keys, _what in welcome.rows()],
                         ["Super + Mellanslag", "Super + E", "Super + T", "Super + A", "Super + F1", "Super + Esc"])
        self.assertIn("? för att fråga AI", welcome.rows()[0][1])
        # Without a panel the desktop's menu is where the mouse begins: the same words as
        # Kortkommandon, and that a right-click shows it too.
        import shortcuts
        self.assertTrue(welcome.rows()[-1][1].startswith(shortcuts.DESKTOP["menu"]))
        self.assertIn("Högerklick på skrivbordet", welcome.rows()[-1][1])
        lang.use("en")
        try:
            self.assertEqual(welcome.rows()[-1][1], "The desktop's menu: Search, Programs, Settings and more. "
                                                     "A right-click on the desktop shows it too.")
        finally:
            lang.use("sv")
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn("if welcome.due(xdg.config(), os.environ):", ui)
        for script in ("tests/tour.sh", "tests/store_tour.sh"):
            self.assertIn("KLART_WELCOME=0 exec klart desktop", (ROOT / script).read_text(), script)
        self.assertIn("KLART_WELCOME=0 exec klart-vakt", (ROOT / "tests/gui.sh").read_text())
        smoke = (ROOT / "scripts/smoke").read_text()
        self.assertIn('send("esc")', smoke.split("deadline = time.monotonic() + timeout")[0])


class Requests(unittest.TestCase):
    def test_how_klart_asks_the_ai(self):
        self.assertEqual(aiactions.request("?hur byter jag skrivare"), ("fråga", "hur byter jag skrivare"))
        self.assertIsNone(aiactions.request("?   "))
        self.assertEqual(aiactions.request("sammanfatta:/h/e/Rapport.odt"), ("sammanfatta", "/h/e/Rapport.odt"))
        self.assertEqual(aiactions.request("/h/e/Rapport.pdf"), ("fil", "/h/e/Rapport.pdf"))
        self.assertIsNone(aiactions.request("skriva"))  # A mode, handled before.
        self.assertEqual(aiactions.search_question("  ? vad är klockan i Tokyo "), "vad är klockan i Tokyo")
        self.assertIsNone(aiactions.search_question("Firefox"))

    def test_the_search_sends_unmatched_questions_to_the_ai(self):
        klart = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"), run_name="klart_test")
        klart["choose"].__globals__["look"] = lambda *_: []  # Not this computer's settings and theme.
        typed = []

        class Done:
            returncode, stdout = 0, "? hur byter jag skrivare\n"
        self.assertIsNone(klart["choose"](["Firefox"], "Sök", run=lambda *a, **k: Done(), typed=typed.append))
        self.assertEqual(typed, ["? hur byter jag skrivare"])
        self.assertEqual(klart["ai_question"](typed[0]), "hur byter jag skrivare")
        self.assertIsNone(klart["ai_question"]("Firefox"))

        class Picked:
            returncode, stdout = 0, "Firefox\n"
        self.assertEqual(klart["choose"](["Firefox"], "Sök", run=lambda *a, **k: Picked(), typed=typed.append), "Firefox")
        # Short enough to read at a glance; the ? stands on the AI line under the field instead.
        self.assertEqual(klart["PLACEHOLDER"]["search"], "Program, filer och inställningar")
        self.assertIn("AI" + klart["SEP"] + "skriva, kod och bilder · ? frågar", klart["CORE"])


class Actions(unittest.TestCase):
    def test_saved_answers_go_beside_their_document_and_never_replace_anything(self):
        with tempfile.TemporaryDirectory() as base:
            report = Path(base, "Rapport.odt")
            report.write_text("x")
            self.assertEqual(aiactions.file_for("Vad står det?", report), Path(base, "Rapport – AI.md"))
            Path(base, "Rapport – sammanfattning.md").write_text("gammal")
            self.assertEqual(aiactions.summary_file(report), Path(base, "Rapport – sammanfattning 2.md"))
            self.assertEqual(aiactions.file_for("Hur byter jag skrivare?", folder=base),
                             Path(base, "Hur byter jag skrivare.md"))
        self.assertEqual(aiactions.text_of(" Fråga ", "Svar \n"), "# Fråga\n\nSvar\n")
        self.assertEqual(aiactions.title("Hur/varför .. funkar ../etc?"), "Hur varför funkar etc")

    def test_a_note_lands_in_anteckningar_ai_svar(self):
        with tempfile.TemporaryDirectory() as home:
            page = aiactions.note("Hur byter jag skrivare?", "Öppna Inställningar.", Path(home))
            self.assertEqual(page, Path(home, "Anteckningar/AI/Svar/Hur byter jag skrivare.md"))
            self.assertEqual(page.read_text(), "# Hur byter jag skrivare?\n\nÖppna Inställningar.\n")
            again = aiactions.note("Hur byter jag skrivare?", "Igen.", Path(home))
            self.assertEqual(again.name, "Hur byter jag skrivare 2.md")

    def test_code_goes_to_projekt_ai_with_its_language(self):
        answer = "Så här:\n```python\nprint('hej')\n```\nOch:\n```\nprint(2)\n```"
        self.assertEqual(aiactions.code(answer), ("print('hej')\n\nprint(2)", ".py"))
        self.assertEqual(aiactions.code("Inget kod här."), ("", ".txt"))
        with tempfile.TemporaryDirectory() as base:
            from datetime import datetime
            path = aiactions.code_file(answer, base, datetime(2026, 12, 23, 13, 30))
            self.assertEqual(path, Path(base, "ai-2026-12-23-1330.py"))
            self.assertEqual(path.read_text(), "print('hej')\n\nprint(2)\n")
            self.assertIsNone(aiactions.code_file("Inget.", base))


class Place(unittest.TestCase):
    def test_speed_and_where_the_model_runs(self):
        self.assertEqual(ai.speed({"eval_count": 120, "eval_duration": 15_000_000_000}), 8.0)
        self.assertIsNone(ai.speed({"eval_count": 0}))
        self.assertEqual(ai.place(4_000, 0), "processor")
        self.assertEqual(ai.place(4_000, 4_000), "grafik")
        self.assertEqual(ai.place(4_000, 1_000), "grafik och processor")
        lang.use("sv")
        self.assertEqual(ai.status_line("qwen3.5:4b"), "Lokalt · qwen3.5:4b")
        self.assertEqual(ai.status_line("qwen3.5:4b", "processor", 8.04), "Lokalt · qwen3.5:4b\nprocessor · 8,0 token/s")
        self.assertEqual(ai.status_line("qwen3.5:4b", "grafik", 21.4, live=True),
                         "Lokalt · livesystem · qwen3.5:4b\ngrafik · 21 token/s")
        lang.use("en")
        try:
            self.assertEqual(ai.status_line("m", "grafik", 8.04), "Local · m\ngraphics · 8.0 tokens/s")
        finally:
            lang.use("sv")


if __name__ == "__main__":
    unittest.main()
