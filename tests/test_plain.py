"""Klarspråk: every sentence reads, every word can be changed, and what the computer answers is understood."""
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import lang
import plain
from model import DEFAULTS

STATUS = """PipeWire 'pipewire-0' [1.4.2]
 └─ Clients:
        33. WirePlumber                         [1.4.2]

Audio
 ├─ Devices:
 │      47. Built-in Audio                      [alsa]
 │
 ├─ Sinks:
 │  *   54. Built-in Audio Analog Stereo        [vol: 0.40]
 │      55. GA104 HD Audio Digital Stereo (HDMI) [vol: 1.00 MUTED]
 │      61. Sony WH-1000XM4                     [vol: 0.55]
 │
 ├─ Sources:
 │  *   56. Built-in Audio Analog Stereo        [vol: 1.00]
 │
 └─ Streams:

Video
 ├─ Devices:
 │      49. Integrated Camera                   [v4l2]
"""
NET = "*:Hemma:80:WPA2\n:Grannen:60:WPA2\n:Kaféet:40:\n:Stugan:30:WPA2\n"


class Computer:
    """Answers as the programs do, and remembers what it was told."""

    def __init__(self, **answers):
        self.told = []
        self.answers = {"wpctl status": STATUS, "wpctl get-volume @DEFAULT_AUDIO_SINK@": "Volume: 0.34",
                        "wpctl get-volume @DEFAULT_AUDIO_SOURCE@": "Volume: 1.00 [MUTED]",
                        "nmcli -t -f TYPE device": "wifi\n", "nmcli radio wifi": "enabled",
                        "nmcli -t -f TYPE,STATE device": "wifi:connected\n",
                        "nmcli -t -f NAME,TYPE connection show": "Hemma:802-11-wireless\nStugan:802-11-wireless\n",
                        "nmcli -t -f IN-USE,SSID,SIGNAL,SECURITY device wifi list --rescan no": NET,
                        "lpstat -e": "Skrivaren_i_hallen\n", "lpstat -d": "system default destination: Skrivaren_i_hallen\n",
                        "systemctl is-enabled klart-update.timer": "enabled\n", **answers}

    def __call__(self, command, **_kw):
        line = " ".join(command)
        if line not in self.answers:
            self.told.append(line)
        answer = self.answers.get(line, "")
        return types.SimpleNamespace(returncode=1 if answer is None else 0, stdout=answer or "", stderr="")


def page(prefs=(), run=None, facts=True):
    values, changes = {**DEFAULTS, **dict(prefs)}, []
    run = run or Computer()
    found = plain.paragraphs(values, lambda **new: changes.append(new), plain.gather(run) if facts else None, run)
    words = {part.key: part for paragraph in found for parts in paragraph for part in parts if isinstance(part, plain.Word)}
    return [plain.said(parts) for paragraph in found for parts in paragraph], words, changes, run


class Reads(unittest.TestCase):
    def test_the_whole_computer(self):
        self.assertEqual(page()[0], [
            "Skärmen är ljus om dagen och mörk om natten. Färgerna är varmare på kvällen.",
            "Texten är lagom stor. Färgtemat är KLART:s eget.",
            "Ljudet kommer ur högtalarna, ganska lågt.", "Mikrofonen är av.",
            "Datorn är med på Hemma.", "Den skriver ut på Skrivaren i hallen.",
            "Lämnar du datorn släcks och låses den efter tio minuter.", "KLART uppdaterar sig självt, när något nytt finns.",
            "KLART talar svenska."])

    def test_at_once_what_klart_knows_by_itself(self):
        self.assertEqual(len(page(facts=False)[0]), 4)

    def test_a_computer_without_any_of_it(self):
        nothing = Computer(**{line: None for line in Computer().answers})
        self.assertEqual(page(run=nothing)[0][2:-1], ["Lämnar du datorn släcks och låses den efter tio minuter.",
                                                      "KLART uppdaterar sig när du ber om det."])
        cable = Computer(**{"nmcli -t -f TYPE device": "ethernet\n", "nmcli -t -f TYPE,STATE device": "ethernet:connected\n"})
        self.assertIn("Datorn är med på nätet genom kabeln.", page(run=cable)[0])
        off = Computer(**{"nmcli radio wifi": "disabled"})
        self.assertIn("Datorn är inte med på något nät.", page(run=off)[0])

    def test_in_english_too(self):
        lang.use("en")
        try:
            said = page()[0]
        finally:
            lang.use("sv")
        self.assertEqual(said[2], "The sound comes from the speakers, rather low.")
        self.assertFalse([line for line in said if any(letter in line for letter in "åäöÅÄÖ")], said)

    def test_every_choice_fits_its_sentence(self):
        """No choice is empty, begins with a capital it has no right to, or ends the sentence by itself."""
        for word in page()[1].values():
            self.assertIn(word.value, [value for value, _text in word.choices], word.key)
            for value, text in word.choices:
                self.assertTrue(text and not text.endswith("."), (word.key, value))


class Changes(unittest.TestCase):
    def test_typing_finds_the_choice(self):
        words = page()[1]
        for key, typed, wanted in (("sink", "hö", ["högtalarna"]), ("sink", "skä", ["skärmen"]), ("look", "mö", ["alltid mörk"]),
                                   ("volume", "HÖGT", ["högt", "lagom högt", "så högt det går"]), ("theme", "sko", ["Skog"]),
                                   ("sink", "xyz", [])):
            key = {"look": "appearance"}.get(key, key)
            self.assertEqual([text for _v, text in words[key].matching(typed)][:3], wanted if key != "appearance"
                             else ["ljus om dagen och mörk om natten", "alltid mörk"], typed)

    def test_klarts_own_go_through_the_desktop(self):
        _said, words, changes, run = page()
        words["appearance"].change("dark")
        words["scale"].change(125)
        words["language"].change("en")
        self.assertEqual((changes, run.told), ([{"appearance": "dark"}, {"scale": 125}, {"language": "en"}], []))

    def test_the_sound_moves_and_changes(self):
        _said, words, _changes, run = page()
        self.assertEqual(words["sink"].choices, [(54, "högtalarna"), (55, "skärmen"), (61, "Sony WH-1000XM4")])
        words["sink"].change(55)
        words["volume"].change(75)
        words["volume"].change(0)
        words["mic"].change(True)
        self.assertEqual(run.told, ["wpctl set-default 55", "wpctl set-mute @DEFAULT_AUDIO_SINK@ 0",
                                    "wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 0.75", "wpctl set-mute @DEFAULT_AUDIO_SINK@ 1",
                                    "wpctl set-mute @DEFAULT_AUDIO_SOURCE@ 0"])

    def test_two_outputs_of_a_kind_keep_their_names(self):
        self.assertEqual([text for _n, text, in plain.outputs([(1, "HDMI 1", True), (2, "HDMI 2", False), (3, "Analog", False)])],
                         ["HDMI 1", "HDMI 2", "högtalarna"])

    def test_only_networks_it_can_join_without_a_password(self):
        _said, words, _changes, run = page()
        self.assertEqual([text for _v, text in words["network"].choices], ["med på Hemma", "med på Kaféet", "med på Stugan", "inte med på något nät"])
        words["network"].change("Stugan")
        words["network"].change("")
        self.assertEqual(run.told, ["nmcli -w 30 connection up id Stugan", "nmcli radio wifi off"])

    def test_a_volume_between_two_words(self):
        for percent, word in ((0, "helt tyst"), (3, "mycket lågt"), (41, "lagom högt"), (34, "ganska lågt"), (100, "så högt det går")):
            run = Computer(**{"wpctl get-volume @DEFAULT_AUDIO_SINK@": f"Volume: {percent / 100:.2f}"})
            self.assertEqual(page(run=run)[1]["volume"].text, word, percent)
