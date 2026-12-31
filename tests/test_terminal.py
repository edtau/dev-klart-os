"""KLART Terminal: foot's options, titles, colours that read in daylight, the quiet prompt, and
that KLART starts it everywhere a terminal opens (foot only as a reserve)."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import lang  # noqa: E402
import palette  # noqa: E402
import storethemes  # noqa: E402
import termopts  # noqa: E402

D = runpy.run_path(str(ROOT / "scripts/desktop-deb"), run_name="klart_desktop_deb")


def ratio(a, b):
    def luminance(color):
        values = [int(color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        r, g, b = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in values)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


class Options(unittest.TestCase):
    def test_foots_words_work(self):
        p = termopts.parse
        self.assertEqual(p([]), {"cwd": None, "title": None, "hold": False, "command": []})
        self.assertEqual(p(["--working-directory=/tmp/x y"])["cwd"], "/tmp/x y")
        self.assertEqual(p(["--hold", "klart-hardware"]), {"cwd": None, "title": None, "hold": True,
                                                           "command": ["klart-hardware"]})
        store = p(["--title", "GIMP", "bash", "-c", "apt install gimp", "klart-butik", "--hold"])
        self.assertEqual(store["title"], "GIMP")
        self.assertEqual(store["command"], ["bash", "-c", "apt install gimp", "klart-butik", "--hold"])
        self.assertEqual(p(["--font=Mono:size=20", "top"])["command"], ["top"])  # foot's own: ignored.
        self.assertEqual(p(["-e", "--hold"])["command"], ["--hold"])
        self.assertEqual(p(["--", "-x"])["command"], ["-x"])

    def test_titles_name_the_folder_as_klart_does(self):
        lang.use("sv")
        self.assertEqual(termopts.folder_title("/home/eddie", "/home/eddie"), "Hem")
        self.assertEqual(termopts.folder_title("/home/eddie/Projekt", "/home/eddie"), "Projekt")
        self.assertEqual(termopts.folder_title("/", "/home/eddie"), "/")
        self.assertEqual(termopts.folder_title(None), "Terminal")
        lang.use("en")
        try:
            self.assertEqual(termopts.folder_title("/home/eddie", "/home/eddie"), "Home")
        finally:
            lang.use("sv")

    def test_klart_terminal_first_foot_as_reserve(self):
        self.assertEqual(termopts.terminal(lambda c: "/usr/bin/" + c), "klart-terminal")
        self.assertEqual(termopts.terminal(lambda c: None), "foot")


class Colours(unittest.TestCase):
    def test_every_colour_reads_in_daylight_and_at_night(self):
        for dark in (False, True):
            t = palette.terminal(dark)
            self.assertEqual(t["background"], palette.colors(dark)["paper"].lstrip("#"))
            self.assertEqual(t["cursor"], palette.colors(dark)["mark"].lstrip("#"))
            self.assertGreaterEqual(ratio(t["foreground"], t["background"]), 7)
            for n in range(1, 8):
                for kind in ("regular", "bright"):
                    self.assertGreaterEqual(ratio(t[f"{kind}{n}"], t["background"]), 4.5, (dark, kind, n))

    def test_foot_follows_as_a_reserve_and_a_foot_ini_of_your_own_stays(self):
        light, dark = storethemes.foot_ini("", False), storethemes.foot_ini("", True)
        self.assertTrue(light.startswith(storethemes.FOOT_MARK))
        self.assertIn("background=ffffff", light)
        self.assertIn("background=1c2226", dark)
        self.assertIn("title=Terminal", light)
        self.assertEqual(storethemes.foot_ini(light, True), dark)  # KLART's: follows the switch.
        seeded = (ROOT / "desktop/foot.ini").read_text()
        self.assertTrue(seeded.startswith(storethemes.FOOT_MARK))  # The old seeded file is KLART's too.
        own = "font=Hack:size=14\n"
        self.assertEqual(storethemes.foot_ini(own, False), own)
        paths = {str(p) for p, _m in storethemes.files({"dark": False}, None, Path("/c"), Path("/d"), lambda c: c == "foot")}
        self.assertEqual(paths, {"/c/foot/foot.ini"})


class Prompt(unittest.TestCase):
    def run_bash(self, bashrc):
        with tempfile.TemporaryDirectory() as home:
            Path(home, ".bashrc").write_text(bashrc)
            done = subprocess.run(["bash", "--rcfile", str(ROOT / "desktop/terminal-bashrc"), "-i", "-c",
                                   'printf "%s" "$PS1"'], env={"HOME": home, "PATH": os.environ["PATH"], "TERM": "dumb"},
                                  capture_output=True, text=True, timeout=10)
        return done.stdout

    def test_debians_prompt_becomes_quiet(self):
        debian = r"PS1='${debian_chroot:+($debian_chroot)}\u@\h:\w\$ '" + "\n"
        self.assertEqual(self.run_bash(debian), r"\[\e[2m\]\w\[\e[0m\] › ")

    def test_without_a_bashrc_bashs_own_prompt_becomes_quiet_too(self):
        self.assertEqual(self.run_bash("PS1='\\s-\\v\\$ '\n"), r"\[\e[2m\]\w\[\e[0m\] › ")

    def test_a_prompt_of_your_own_stays(self):
        self.assertEqual(self.run_bash("PS1='>> '\n"), ">> ")
        debian_kept = r"PS1='\u@\h:\w\$ '" + "\nKLART_OWN_PROMPT=1\n"
        self.assertEqual(self.run_bash(debian_kept), r"\u@\h:\w\$ ")


class Everywhere(unittest.TestCase):
    def test_shipped_in_the_package_and_on_the_iso(self):
        for name in ("terminal.py", "termopts.py", "terminal-bashrc"):
            self.assertIn(name, D["ASSETS"])
        self.assertIn("usr/bin/klart-terminal", D["EXTRA"])
        self.assertIn("usr/share/applications/se.klart.Terminal.desktop", D["EXTRA"])
        self.assertIn("gir1.2-vte-2.91", D["DEPENDS"].split(", "))
        self.assertIn("gir1.2-vte-2.91", (ROOT / "live/config/package-lists/klart.list.chroot").read_text().split())
        entry = (ROOT / "packaging/se.klart.Terminal.desktop").read_text()
        self.assertIn("Exec=klart-terminal", entry)
        self.assertIn("StartupWMClass=se.klart.Terminal", entry)
        wrapper = ROOT / "packaging/klart-terminal"
        self.assertTrue(os.access(wrapper, os.X_OK))
        self.assertIn("/usr/share/klart/terminal.py", wrapper.read_text())

    def test_every_caller_starts_klarts_terminal(self):
        klart = (ROOT / "live/config/includes.chroot/usr/local/bin/klart").read_text()
        self.assertIn('TERM = "klart-terminal" if os.path.exists("/usr/bin/klart-terminal") else "foot"', klart)
        self.assertNotIn('("foot", ', klart)
        self.assertIn("os.execvp(TERM, [TERM, *rest])", klart)
        for name in ("settingspage.py", "folder.py", "catalog.py"):
            code = (ROOT / "desktop" / name).read_text()
            self.assertNotIn('"foot", ', code, name)
            # Utforskaren asks the desktop, which has the running terminal open another window.
            self.assertIn("self.win.app.terminal(" if name == "folder.py" else "termopts.terminal()", code, name)

    def test_the_window_is_klarts(self):
        code = (ROOT / "desktop/terminal.py").read_text()
        self.assertIn('GLib.set_prgname("se.klart.Terminal")', code)  # Wayfire's glass: "se.klart".
        self.assertIn("glass(self)", code)
        self.assertIn("follow(", code)  # Light and dark with the desktop.
        self.assertIn("tabs = self.tabs.get_n_pages() > 1\n        self.tabs.set_show_tabs(tabs)", code)  # Tabs with two.
        self.assertIn("name.set_visible(not tabs)", code)  # Then the tab row names the folder, as in Utforskaren.
        self.assertEqual(code.count("self.tabbed()"), 2)  # On every new and closed tab.



class Helpers(unittest.TestCase):
    """Sök, Ctrl + click on a path, Förklara med AI and the dot for a finished command."""

    def test_search_finds_exactly_what_was_typed(self):
        import re
        self.assertEqual(termopts.search_pattern("a.b*c"), re.escape("a.b*c"))
        self.assertTrue(re.search(termopts.search_pattern("[x]"), "så [x] här"))

    def test_paths_that_exist_open_their_folder(self):
        with tempfile.TemporaryDirectory() as base:
            home = Path(base)
            (home / "Projekt/kod").mkdir(parents=True)
            (home / "Projekt/kod/main.py").write_text("")
            self.assertEqual(termopts.path_target("~/Projekt/kod/main.py.", base, home), home / "Projekt/kod/main.py")
            self.assertEqual(termopts.path_target("kod/main.py", home / "Projekt", home), home / "Projekt/kod/main.py")
            self.assertEqual(termopts.path_target("~", base, home), home)
            self.assertIsNone(termopts.path_target("/finns/inte", base, home))
            self.assertIsNone(termopts.path_target("  ", base, home))
            self.assertEqual(termopts.folder_of(home / "Projekt/kod/main.py"), home / "Projekt/kod")
            self.assertEqual(termopts.folder_of(home / "Projekt"), home / "Projekt")
        import re
        found = [m.group(0) for m in re.finditer(termopts.PATH, "fel i ~/Projekt/a.py och ./build/ och src/x.c, inte här")]
        self.assertEqual(found, ["~/Projekt/a.py", "./build/", "src/x.c,"])

    def test_explain_sends_the_end_of_a_long_error_and_asks_plainly(self):
        self.assertIsNone(termopts.explain_argument("  "))
        long = "rad\n" * 2000 + "Error: slut"
        argument = termopts.explain_argument(long)
        self.assertTrue(argument.startswith("förklara:") and argument.endswith("Error: slut"))
        self.assertLessEqual(len(argument), len("förklara:") + termopts.EXPLAIN_LIMIT)
        question = termopts.explain_question("ls: /x: No such file", "/home/eddie/Projekt")
        self.assertIn("Det kom i terminalen i /home/eddie/Projekt.", question)
        self.assertTrue(question.endswith("```\nls: /x: No such file\n```"))
        sys.path.insert(0, str(ROOT / "desktop"))
        import aiactions
        self.assertEqual(aiactions.request("förklara:fel"), ("förklara", "fel"))
        self.assertIsNone(aiactions.request("förklara:  "))

    def test_a_long_command_ending_is_said_once(self):
        done = termopts.Finished(long=10)
        self.assertFalse(done.update(False, 0))
        self.assertFalse(done.update(True, 1))
        self.assertFalse(done.update(True, 5))
        self.assertTrue(done.update(False, 12))
        self.assertFalse(done.update(False, 13))
        self.assertFalse(done.update(True, 20))
        self.assertFalse(done.update(False, 22))  # Short: no dot.

if __name__ == "__main__":
    unittest.main()
