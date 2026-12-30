"""KLART's own password question (desktop/auth.py): who is asked, what the window says, the talk with
polkit's helper, and that only polkit can ask. The window itself is in tests/auth_probe.py."""
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import auth  # noqa: E402
import catalog  # noqa: E402

SAME = lambda text, **fields: text.format(**fields) if fields else text  # noqa: E731
HELPER = """#!/bin/sh
# As polkit's helper: the cookie, a question, an answer.
read -r cookie
[ "$cookie" = kaka ] || { echo FAILURE; exit 1; }
[ "$1" = las ] && { echo FAILURE; exit 1; }
printf 'PAM_TEXT_INFO Hej d\\303\\244r\\n\n'
printf 'PAM_PROMPT_ECHO_OFF L\\303\\266senord: \n'
read -r word
[ "$word" = "rätt ord" ] && echo SUCCESS || echo FAILURE
"""


def person(uid):
    names = {1000: "eddie", 1001: "eva"}
    return names[uid]


class Words(unittest.TestCase):
    def test_your_own_password_first(self):
        users = [("unix-user", {"uid": 1001}), ("unix-user", {"uid": 1000})]
        self.assertEqual(auth.who(users, 1000, person), "eddie")
        self.assertEqual(auth.who(users, 1002, person), "eva")  # Not allowed yourself: an administrator.
        self.assertEqual(auth.who([("unix-user", {"uid": 5}), ("unix-user", {"uid": 1001})], 1000, person), "eva")
        self.assertIsNone(auth.who([("unix-group", {"gid": 27})], 1000, person))

    def request(self, action, message):
        return auth.Request(action, message, "kaka", "eddie")

    def test_the_store_says_which_program(self):
        text = "Ange ditt lösenord för att installera eller ta bort ett program: /usr/sbin/klart-program install gimp"
        ask = "Skriv ditt lösenord för att fortsätta."
        self.assertEqual(auth.words(self.request("se.klart.program", text), SAME, catalog.BY_KEY), ("Installera GIMP", ask))
        self.assertEqual(auth.words(self.request("se.klart.program", text.replace("install g", "remove g")), SAME,
                                    catalog.BY_KEY), ("Ta bort GIMP", ask))
        # An older policy, or a key the store does not know: nothing made up.
        for odd in ("Ange ditt lösenord", text.replace("gimp", "okand"), text + " x"):
            self.assertEqual(auth.words(self.request("se.klart.program", odd), SAME, catalog.BY_KEY),
                             ("Lösenord behövs", ask))

    def test_another_program_says_it_in_its_own_words(self):
        said = "Autentisering krävs för att ändra systeminställningar för nätverk"
        self.assertEqual(auth.words(self.request("org.freedesktop.NetworkManager.x", said), SAME, catalog.BY_KEY),
                         ("Lösenord behövs", said))

    def test_the_policy_gives_the_command_and_the_command_is_the_stores(self):
        policy = (ROOT / "packaging/se.klart.program.policy").read_text()
        self.assertEqual(policy.count(": $(command_line)</message>"), 2)
        command = " ".join(catalog.helper_command("install", "gimp")[1:])
        self.assertEqual(auth.STORE.search("x: " + command).groups(), ("install", "gimp"))

    def test_every_text_is_in_english_too(self):
        import json
        english = json.loads((ROOT / "desktop/en.json").read_text())
        for text in ("Lösenord behövs", "Skriv ditt lösenord för att fortsätta.", "Fortsätt",
                     "Fel lösenord. Försök igen.", "Avbryt", "Lösenord", "Lösenord för"):
            self.assertIn(text, english)

    def test_the_helper_must_be_polkits(self):
        with tempfile.NamedTemporaryFile() as plain:
            self.assertFalse(auth.usable(plain.name))  # Not setuid root.
        self.assertFalse(auth.usable("/finns/inte"))

    def test_the_session_starts_no_other_agent(self):
        start = (ROOT / "live/config/includes.chroot/etc/xdg/labwc/autostart").read_text()
        self.assertNotIn("\nlxpolkit", start)  # The desktop starts it, only when its own cannot ask.
        self.assertIn("auth.start(self)", (ROOT / "desktop/ui.py").read_text())


@unittest.skipIf(auth.Gio is None, "PyGObject is not installed")
class Talk(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.helper = Path(folder.name) / "helper"
        self.helper.write_text(HELPER)
        self.helper.chmod(0o755)

    def talk(self, user, answer):
        """What the window is told, in order."""
        said, context = [], auth.GLib.MainContext.default()

        def asked(text, hidden):
            said.append(("asked", text, hidden))
            talk.send(answer)
        talk = auth.Conversation(auth.Request("a", "m", "kaka", user), asked, lambda text: said.append(("told", text)),
                                 lambda ok, was: said.append(("done", ok, was)), str(self.helper))
        end = time.monotonic() + 10
        while not any(s[0] == "done" for s in said) and time.monotonic() < end:
            context.iteration(False)
            time.sleep(0.002)
        return said

    def test_right_and_wrong(self):
        before = [("told", "Hej där"), ("asked", "Lösenord:", True)]
        self.assertEqual(self.talk("eddie", "rätt ord"), before + [("done", True, True)])
        self.assertEqual(self.talk("eddie", "fel"), before + [("done", False, True)])
        # Refused without a question: the window must not try for ever.
        self.assertEqual(self.talk("las", ""), [("done", False, False)])


class Agent(unittest.TestCase):
    """What polkit calls, without a bus."""
    def setUp(self):
        self.agent = auth.Agent.__new__(auth.Agent)
        self.opened, self.closed = [], []
        self.agent.ask, self.agent.close = self.opened.append, self.closed.append
        self.agent.waiting, self.agent.owner = [], ":1.5"

    def begin(self, cookie, sender=":1.5"):
        call = Mock()
        users = [("unix-user", {"uid": 1000})]
        values = Mock(unpack=lambda: ("a", "m", "", {}, cookie, users))
        with patch.object(auth, "who", lambda identities: "eddie"):
            self.agent.called(None, sender, auth.PATH, "", "BeginAuthentication", values, call)
        return call

    def test_only_polkit_can_ask(self):
        call = self.begin("a", sender=":1.99")
        self.assertEqual((self.opened, self.agent.waiting), ([], []))
        call.return_dbus_error.assert_called_once_with(auth.FAILED, "Not polkit")

    def test_one_question_at_a_time(self):
        first, second = self.begin("a"), self.begin("b")
        self.assertEqual([r.cookie for r in self.opened], ["a"])
        self.opened[0].answer(True)
        first.return_value.assert_called_once_with(None)
        self.assertEqual([r.cookie for r in self.opened], ["a", "b"])
        self.opened[1].answer(None)
        self.assertEqual(second.return_dbus_error.call_args[0][0], auth.CANCELLED)
        self.opened[1].answer(True)  # A second answer to the same question does nothing.
        second.return_value.assert_not_called()

    def test_the_window_goes_when_the_program_gives_up(self):
        call = self.begin("a")
        self.agent.cancel("a")
        self.assertEqual([r.cookie for r in self.closed], ["a"])
        self.assertEqual(call.return_dbus_error.call_args[0][0], auth.CANCELLED)
        self.assertEqual(self.agent.waiting, [])

    def test_lxpolkit_takes_over_once(self):
        reserve = Mock()
        with patch("sys.stderr"):
            agent = auth.Agent(Mock(), Mock(), reserve, subject=("unix-session", {}), helper="/finns/inte")
            agent.give_up("again")
        reserve.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
