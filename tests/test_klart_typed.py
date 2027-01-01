"""What is typed after klart in a terminal is answered there. Sök must not open instead: iso-326 opened it
for "klart matning 20", and the panel then took what was typed next."""
from pathlib import Path
from unittest import mock
import re
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
KLART = ROOT / "live/config/includes.chroot/usr/local/bin/klart"


class Left(Exception):
    """The command went on to its own program."""


class Typed(unittest.TestCase):
    def run_klart(self, *args):
        """What klart started, with a desktop that always answers."""
        started = []

        def spawn(name, command, _env, **_kw):
            started.append(list(command))
            return 0

        def go_on(name, command):
            started.append(list(command))
            raise Left

        with mock.patch("sys.argv", ["klart", *args]), mock.patch("os.posix_spawnp", spawn), \
             mock.patch("os.waitpid", return_value=(0, 0)), mock.patch("os.execv", go_on), \
             mock.patch("os.execvp", go_on):
            try:
                runpy.run_path(str(KLART), run_name="__main__")
            except (Left, SystemExit):
                pass
        return started

    def test_a_word_after_the_command_does_not_open_search(self):
        self.assertEqual(self.run_klart("matning", "20"), [["klart-matning", "20"]])
        self.assertEqual(self.run_klart("matning"), [["klart-matning"]])
        for word in ("fråga", "fraga", "ask"):
            for rest in (["hur uppdaterar jag?"], ["hur", "uppdaterar", "jag?"], ["--prov"]):
                with self.subTest(word=word, rest=rest):
                    started = self.run_klart(word, *rest)
                    self.assertEqual(len(started), 1, started)
                    self.assertEqual(started[0][-len(rest):], rest)
                    self.assertTrue(started[0][-len(rest) - 1].endswith("expert.py"))

    def test_the_computer_tries_itself_from_the_terminal_too(self):
        for rest in ([], ["--sjalv"]):
            started = self.run_klart("prov", *rest)
            self.assertEqual(len(started), 1, started)
            self.assertTrue(" ".join(started[0]).endswith(" ".join(["selftestapp.py", *rest])), started)

    def test_every_command_answered_in_the_terminal_is_known(self):
        text = KLART.read_text(encoding="utf-8")
        last = text[text.rindex('if __name__ == "__main__":'):]
        words = {w for found in re.findall(r"sys\.argv\[1:2\] (?:==|in) (.+):", last) for w in re.findall(r'\["(\w+)"\]', found)}
        self.assertGreaterEqual(words, {"logg", "fonster", "glas", "matning", "fråga", "prov"})
        command = runpy.run_path(str(KLART))["command"]
        for word in words:
            for rest in ([], ["av"], ["a", "b"]):
                with self.subTest(word=word, rest=rest):
                    self.assertEqual(command([word, *rest]), [word])

    def test_search_still_opens_for_nothing_and_for_itself(self):
        for args in ([], ["search"]):
            started = self.run_klart(*args)
            self.assertEqual([c[0] for c in started], ["busctl"])
            self.assertIn("search", started[0])


if __name__ == "__main__":
    unittest.main()
