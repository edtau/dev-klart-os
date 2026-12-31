"""KLART-hjälpen (desktop/expert.py): it finds the right section for a question, reads this
computer's facts without anything personal, and gives a small model short, grounded material."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import expert  # noqa: E402


class Done:
    def __init__(self, out="", code=0):
        self.stdout, self.returncode = out, code


class Search(unittest.TestCase):
    def test_every_trial_question_finds_its_section(self):
        for question, _facts, source in expert.TRIAL:
            found = expert.found_for(question)
            self.assertIn(source, [p.source for p in found], (question, [(p.source, p.title) for p in found]))

    def test_the_answer_is_in_what_is_found(self):
        # The material holds the facts a right answer needs, so the model can copy rather than guess.
        for question, groups, _source in expert.TRIAL:
            text = " ".join(p.title + " " + p.text for p in expert.found_for(question)).lower()
            for group in groups:
                self.assertTrue(any(word in text for word in group), (question, group))

    def test_swedish_forms_meet(self):
        self.assertIn("lås", expert.words("låser"))
        self.assertIn("skärm", expert.words("skärmen"))
        self.assertIn("uppdat", expert.words("uppdateringar"))
        self.assertNotIn("och", expert.words("ljud och bild"))

    def test_one_word_counts_once(self):
        pieces = [expert.Piece("a", "Skärmen", "skärmen skärmen spela in"),
                  expert.Piece("b", "Lås", "Super + L: Lås datorn")]
        found = expert.Index(pieces).search("Hur låser jag skärmen?", k=2)
        self.assertEqual({p.source for p in found}, {"a", "b"})

    def test_headings_inside_code_are_not_sections(self):
        text = "# Ett\nText ett som är lång nog.\n```sh\n# en kommentar\necho hej\n```\n## Två\nText två som är lång nog."
        titles = [p.title for p in expert.sections(text, "x")]
        self.assertEqual(titles, ["Ett", "Två"])

    def test_long_sections_are_cut_for_a_small_model(self):
        text = "# Lång\n" + "\n".join(f"- rad {n} med några ord i" for n in range(200))
        pieces = expert.sections(text, "x")
        self.assertGreater(len(pieces), 3)
        self.assertTrue(all(len(p.text) <= expert.PIECE + expert.PIECE // 3 for p in pieces))
        self.assertGreater(min(len(p.text) for p in pieces), 100)  # No crumbs at the end.

    def test_the_package_carries_the_knowledge(self):
        deb = (ROOT / "scripts/desktop-deb").read_text()
        self.assertIn('"expert.py"', deb)
        self.assertIn("for name in expert.DOCS:", deb)
        for name in expert.DOCS:
            self.assertTrue((ROOT / name).is_file(), name)


class Computer(unittest.TestCase):
    def fake_root(self, lists=False, live=False):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        (root / "etc/apt/sources.list.d").mkdir(parents=True)
        (root / "usr/lib").mkdir(parents=True, exist_ok=True)
        (root / "etc/os-release").write_text('PRETTY_NAME="KLART OS"\nID=debian\n')
        (root / "usr/lib/os-release").write_text('PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nID=debian\n')
        (root / "etc/apt/sources.list").write_text(
            "# comment\ndeb https://deb.debian.org/debian/ trixie main contrib non-free-firmware\n"
            "deb [signed-by=/x.gpg] https://security.debian.org/debian-security trixie-security main\n")
        (root / "etc/apt/sources.list.d/debian.sources").write_text(
            "Types: deb\nURIs: https://deb.debian.org/debian\nSuites: trixie-backports\nComponents: main\n\n"
            "Types: deb\nURIs: https://example.org\nSuites: off\nComponents: main\nEnabled: no\n")
        (root / "var/lib/apt/lists").mkdir(parents=True)
        if lists:
            (root / "var/lib/apt/lists/deb.debian.org_debian_dists_trixie_main_binary-amd64_Packages").write_text("x")
        if live:
            (root / "run/live/medium").mkdir(parents=True)
        self.addCleanup(tmp.cleanup)
        return root

    def run_fake(self, argv, **kw):
        if argv[0] == "dpkg-query":
            return Done("0.5.0~alpha20+b266")
        if argv[:2] == ["systemctl", "--failed"]:
            return Done("bluetooth.service loaded failed failed Bluetooth service\n")
        return Done("", 1)

    def test_facts_from_this_computer(self):
        lines = expert.computer(self.run_fake, self.fake_root(), {"XDG_CURRENT_DESKTOP": "wayfire"})
        text = "\n".join(lines)
        self.assertIn("klart-desktop 0.5.0~alpha20+b266", text)
        self.assertIn("Debian GNU/Linux 13 (trixie)", text)
        self.assertIn("wayfire (frostat glas)", text)
        self.assertIn("trixie (main contrib non-free-firmware)", text)
        self.assertIn("trixie-security (main)", text)
        self.assertIn("trixie-backports (main)", text)
        self.assertNotIn("off (main)", text)  # A switched-off source is not one apt uses.
        self.assertIn("Kör sudo apt update", text)  # No package lists: the ISO's first-start trap.
        self.assertIn("bluetooth.service", text)

    def test_lists_live_and_nothing_personal(self):
        text = "\n".join(expert.computer(self.run_fake, self.fake_root(lists=True, live=True), {}))
        self.assertNotIn("apt update", text)
        self.assertIn("Livesystem", text)
        import getpass
        import socket
        self.assertNotIn(socket.gethostname(), text)
        self.assertNotIn("/home/" + getpass.getuser(), text)

    def test_help_only_for_named_harmless_commands(self):
        calls = []

        def run(argv, **kw):
            calls.append(argv)
            return Done("Usage: nmcli [OPTIONS] OBJECT { COMMAND | help }\n" * 50)
        text = expert.helps("Hur använder jag nmcli och rm -rf?", run, lambda c: "/usr/bin/" + c)
        self.assertEqual(calls, [["nmcli", "--help"]])
        self.assertLessEqual(len(text), expert.HELP_LIMIT)
        self.assertIn("finns inte på datorn", expert.helps("journalctl?", run, lambda c: None))
        for command in expert.HELPFUL:
            self.assertNotIn(command, ("rm", "dd", "mkfs", "sudo", "reboot", "poweroff"))


class Prompt(unittest.TestCase):
    def test_material_is_short_and_grounded(self):
        run = Computer().run_fake
        text = expert.material("Hur uppdaterar jag KLART nu?", run=run, which=lambda c: None, env={})
        self.assertIn("Fakta om datorn:", text)
        self.assertIn("klart-update apply", text)
        self.assertTrue(text.rstrip().endswith(expert.focus(expert.found_for("Hur uppdaterar jag KLART nu?")[0],
                                                             "Hur uppdaterar jag KLART nu?")[-80:]))  # Best last.
        self.assertLess(len(text), expert.LIMIT + 1200)

    def test_only_the_latest_question_carries_material(self):
        turns = [{"role": "user", "content": "Hur uppdaterar jag?", "question": "Hur uppdaterar jag?"},
                 {"role": "assistant", "content": "Kör sudo klart-update apply."},
                 {"role": "user", "content": "Och backa?", "question": "Och backa?"}]
        messages = expert.conversation(turns)
        self.assertEqual(messages[0], {"role": "system", "content": expert.SYSTEM})
        self.assertEqual(messages[1]["content"], "Hur uppdaterar jag?")
        self.assertTrue(messages[3]["content"].startswith("<<<\nFakta om datorn:"))
        self.assertTrue(messages[3]["content"].endswith("Fråga: Och backa?"))

    def test_the_rules_a_small_model_needs(self):
        for rule in ("Hitta aldrig på", "kodblock", "Varna före", "Du kan inte köra något själv", "exakt"):
            self.assertIn(rule, expert.SYSTEM)
        self.assertLess(len(expert.SYSTEM), 600)  # Few rules: the smallest model follows them.

    def test_focus_keeps_the_lines_the_question_is_about(self):
        piece = expert.Piece("debian", "Nätverk", "- Lista nät: `nmcli device wifi list`.\n- DNS: `resolvectl status`.\n"
                             + "\n".join(f"- annat {n}" for n in range(20)))
        text = expert.focus(piece, "Hur listar jag wifi-nät?")
        self.assertTrue(text.startswith("- Lista nät"))
        self.assertLessEqual(len(text.splitlines()), expert.LINES)

    def test_klart_shows_the_lines_that_answer_word_for_word(self):
        # The window and `klart fråga` put these under the model's answer, so the right command is
        # there even when the smallest model gets it wrong. Every trial question gets its fact.
        for question, groups, _source in expert.TRIAL:
            lines = expert.quick(question).lower()
            for group in groups:
                self.assertTrue(any(word in lines for word in group), (question, lines))
            self.assertLessEqual(len(lines.splitlines()), 2 + 2 * 4)
        self.assertIn("Systemet · Tjänster och systemd:", expert.quick("Vilken tjänst har misslyckats?"))
        self.assertEqual(expert.quick("xyzzy plugh"), "")
        self.assertIn('turn["klart"]', (ROOT / "desktop/aiwindow.py").read_text())

    def test_wrapped_markdown_is_read_as_whole_lines(self):
        text = "Med Flutter bygger du appar\noch släpper dem.\n\n1. Öppna **Program**\n   och välj.\n- En rad\n| A | B |\n|---|---|"
        self.assertEqual(expert.logical(text), ["Med Flutter bygger du appar och släpper dem.",
                                                "1. Öppna **Program** och välj.", "- En rad", "| A | B |", "|---|---|"])
        self.assertEqual(expert.tidy("| Backa | `sudo klart-update rollback` |"), "Backa: `sudo klart-update rollback`")
        self.assertEqual(expert.tidy("|---|---|"), "")
        self.assertEqual(expert.tidy("Välj **Installera**."), "Välj Installera.")

    def test_a_long_line_is_cut_between_sentences(self):
        long = " ".join(f"Mening nummer {n} om frostat glas." for n in range(80))
        for piece in expert.sections("# Rubrik\n" + long, "README"):
            self.assertTrue(piece.text.endswith("."), piece.text[-40:])

    def test_the_ai_window_has_a_datorn_mode(self):
        import ai
        self.assertIn("datorn", ai.MODES)
        self.assertIn("datorn", ai.GUIDE)
        window = (ROOT / "desktop/aiwindow.py").read_text()
        self.assertIn("expert.conversation(turns)", window)
        self.assertIn("Gdk.KEY_6", window)
        self.assertIn('["fråga"], ["fraga"], ["ask"]', (ROOT / "live/config/includes.chroot/usr/local/bin/klart").read_text())

    def test_the_command_shows_its_material_without_a_model(self):
        done = subprocess.run([sys.executable, "-B", str(ROOT / "desktop/expert.py"), "--underlag", "Hur låser jag skärmen?"],
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Super + L: Lås datorn", done.stdout)
        self.assertIn("Fråga: Hur låser jag skärmen?", done.stdout)


class InEnglish(unittest.TestCase):
    def test_an_english_question_finds_klarts_keys_and_settings_in_english(self):
        """The knowledge is Swedish, so the key to lock the screen was not found by those words."""
        import lang
        lang.use("en")
        try:
            for question, line in (("How do I lock the screen?", "Super + L: Lock the computer"),
                                   ("How do I open the terminal?", "Super + T: Terminal"),
                                   ("How do I close a window?", "Alt + F4: Close the window"),
                                   ("How do I make the text bigger?", "Display: Settings → Display"),
                                   ("How do I change the wallpaper?", "Wallpaper: Settings → Desktop → Wallpaper"),
                                   ("How do I connect to wifi?", "Wi-Fi: Settings → Network"),
                                   ("How do I install a program?", "Programs: ")):
                shown = expert.shown(question)
                self.assertIn("- " + line, shown, question)
                self.assertNotRegex(shown, "[åäö]", question)
                self.assertIn(line, expert.prompt(question), question)
            self.assertEqual(expert.shown("What is the weather?"), "")
        finally:
            lang.use("sv")
        self.assertFalse([piece for piece in expert.index().pieces if piece.source == "en"], "Swedish has its own")


if __name__ == "__main__":
    unittest.main()


class AtOnce(unittest.TestCase):
    """On an old processor the model takes a minute; KLART's own lines must not wait for it."""

    def test_klart_fraga_prints_the_lines_before_the_ai_starts(self):
        import contextlib
        import io
        from unittest.mock import patch
        import ai
        order = []
        out = io.StringIO()

        class Client:
            def has(self, _model):
                return True

            def chat(self, *_args, **_kwargs):
                order.append(("svar", out.getvalue()))
        with patch.object(ai, "Ollama", Client), \
                patch.object(ai, "start", lambda _client: order.append(("start", out.getvalue()))), \
                patch.object(expert, "chosen_model", lambda: "qwen3.5:4b"), contextlib.redirect_stdout(out):
            self.assertEqual(expert.main(["Hur", "låser", "jag", "skärmen?"]), 0)
        self.assertEqual([step for step, _ in order], ["start", "svar"])
        self.assertIn("Super + L", order[0][1])  # Printed before Ollama was even started.

    def test_the_window_shows_the_lines_before_the_answer_begins(self):
        source = (ROOT / "desktop/aiwindow.py").read_text()
        send = source[source.index("    def send(self):"):source.index("    def stream(self")]
        self.assertLess(send.index("self.show_klart(turn)"), send.index('"\\nAI\\n"'))
        self.assertNotIn("expert.shown", send)  # Read once, on the window's own thread.
        self.assertIn("expert.shown", source[source.index("    def show_klart"):source.index("    def show_turn")])
