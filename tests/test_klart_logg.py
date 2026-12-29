"""klart logg: the desktop's log in the desktop's language, and only text a person can read."""
import contextlib
import io
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import lang  # noqa: E402

K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
SESSION = ROOT / "live/config/includes.chroot/usr/local/bin/klart-session"


class Logg(unittest.TestCase):
    def shown(self, code, session, wayfire):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "session.log"
            log.write_text(session)
            (Path(tmp) / "wayfire.log").write_bytes(wayfire)
            out = io.StringIO()
            lang.use(code)
            try:
                with patch.dict(K["show_log"].__globals__, SESSION_LOG=log, _T=[lang.T]), \
                        patch.object(K["subprocess"], "run", side_effect=OSError), contextlib.redirect_stdout(out):
                    K["show_log"]()
            finally:
                lang.use("sv")
            return out.getvalue()

    def test_the_fallback_line_in_english(self):
        line = "Wayfire avslutades efter start (255); KLART startar Labwc."
        self.assertIn(line, SESSION.read_text().replace("($code)", "(255)"))  # The line klart-session writes.
        text = self.shown("en", line + "\n", b"")
        self.assertIn("Wayfire stopped right after starting (255); KLART starts Labwc.", text)
        self.assertNotIn("avslutades", text)
        self.assertIn(line, self.shown("sv", line + "\n", b""))

    def test_klart_vakts_lines_in_english(self):
        text = self.shown("en", "Skrivbordet stannade (139); KLART startar om det.\n"
                                "Skrivbordet stannade 4 gånger på en minut (139); KLART slutar starta om det.\n", b"")
        self.assertIn("The desktop stopped (139); KLART starts it again.", text)
        self.assertIn("The desktop stopped 4 times in a minute (139); KLART stops starting it again.", text)
        vakt = (ROOT / "live/config/includes.chroot/usr/local/bin/klart-vakt").read_text()
        self.assertIn('echo "Skrivbordet stannade ($code); KLART startar om det."', vakt)

    def test_no_bytes_from_a_crash(self):
        """A backtrace's frames are addresses and stray bytes: KLART Terminal showed them as �."""
        crash = (b"EE 29-12-26 08:45:01.123 - #7  \xc3w\x8b\x01 \xc3w\x8b |\n"
                 b"EE 29-12-26 08:45:01.124 - #8  (\x9fE\x01 (\x9fE |\n")
        text = self.shown("sv", "", crash)
        self.assertNotIn("\ufffd", text)
        self.assertNotIn("#7", text)
        self.assertIn("ett fel utan läsbar text", text)
        message = b"EE 29-12-26 08:45:01.123 [src/core/output.cpp:12] Failed to create renderer\n"
        self.assertIn("Failed to create renderer", self.shown("en", "", message))
        self.assertIn("Wayfire: no errors", self.shown("en", "", b"II all good\n"))


if __name__ == "__main__":
    unittest.main()
