"""Wi-Fi in Inställningar → Nätverk (desktop/wifi.py): nmcli's lines, and a password never on a
command line."""
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import wifi  # noqa: E402

LIST = """ :Grannen:42:WPA2
*:Hemma\\:5G:78:WPA2 WPA3
 :Hemma\\:5G:91:WPA2 WPA3
 ::60:WPA2
 :Kafé:64:--
 :Grannen:70:WPA2
"""
SAVED = "Hemma\\:5G:802-11-wireless\nKabel:802-3-ethernet\nKafé:802-11-wireless\n"


class Calls:
    """A stand-in for subprocess.run that answers like nmcli and remembers what it was asked."""

    def __init__(self, fail=()):
        self.calls, self.fail = [], fail

    def __call__(self, command, **kwargs):
        self.calls.append((command, kwargs.get("input")))
        code = 4 if any(word in command for word in self.fail) else 0
        out = {"device": "wifi\nethernet\nloopback\n", "radio": "enabled\n"}.get(command[-1], "")
        if command[1:4] == ["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY"]:
            out = LIST
        elif command[1:4] == ["-t", "-f", "NAME,TYPE"]:
            out = SAVED
        return subprocess.CompletedProcess(command, code, out, "Error: Connection activation failed: Secrets were required.\n" if code else "")


class Parse(unittest.TestCase):
    def test_one_row_per_name_in_use_first_then_strongest(self):
        found = wifi.networks(Calls())
        self.assertEqual([(n.ssid, n.signal, n.active) for n in found],
                         [("Hemma:5G", 78, True), ("Grannen", 70, False), ("Kafé", 64, False)])
        self.assertEqual([(n.secure, n.known) for n in found], [(True, True), (True, False), (False, True)])

    def test_escaped_fields_and_bars(self):
        self.assertEqual(wifi.fields("a\\:b:c\\\\:"), ["a:b", "c\\", ""])
        self.assertEqual([wifi.bars(s) for s in (0, 5, 30, 55, 80, 100)], [0, 1, 2, 3, 4, 4])

    def test_what_there_is(self):
        self.assertEqual(wifi.available(Calls()), "wifi")
        no_wifi = lambda command, **_k: subprocess.CompletedProcess(command, 0, "ethernet\n", "")
        self.assertEqual(wifi.available(no_wifi), "none")
        def missing(*_a, **_k):
            raise FileNotFoundError("nmcli")
        self.assertIsNone(wifi.available(missing))
        self.assertEqual(wifi.networks(missing), [])


class Join(unittest.TestCase):
    def test_a_new_network_gets_its_password_on_stdin_only(self):
        run = Calls()
        new = wifi.Network("Grannen", 70, True)
        self.assertEqual(wifi.connect(new, "hemligt ord", run), (True, ""))
        commands = [c for c, _i in run.calls]
        self.assertTrue(all("hemligt ord" not in " ".join(c) for c in commands), commands)
        self.assertEqual(commands[0][:4], ["nmcli", "connection", "add", "type"])
        self.assertIn(["passwd-file", "/dev/stdin"], [c[-2:] for c in commands])
        self.assertEqual(run.calls[1][1], "802-11-wireless-security.psk:hemligt ord\n")

    def test_a_wrong_password_is_never_kept(self):
        run = Calls(fail=("passwd-file",))
        ok, said = wifi.connect(wifi.Network("Grannen", 70, True), "fel", run)
        self.assertFalse(ok)
        self.assertEqual(said, "Connection activation failed: Secrets were required.")
        self.assertEqual(run.calls[-1][0], ["nmcli", "connection", "delete", "id", "Grannen"])
        self.assertEqual(wifi.connect(wifi.Network("Grannen", 70, True), "", run), (False, ""))

    def test_saved_and_open_networks_and_forget(self):
        run = Calls()
        wifi.connect(wifi.Network("Hemma:5G", 78, True, known=True), None, run)
        wifi.connect(wifi.Network("Öppet", 50, False), None, run)
        wifi.forget(wifi.Network("Kafé", 64, False, known=True), run)
        self.assertEqual([c[0] for c in run.calls],
                         [["nmcli", "-w", "30", "connection", "up", "id", "Hemma:5G"],
                          ["nmcli", "-w", "30", "device", "wifi", "connect", "Öppet"],
                          ["nmcli", "connection", "delete", "id", "Kafé"]])


class Page(unittest.TestCase):
    def test_klarts_own_page_replaces_nmtui(self):
        page = (ROOT / "desktop/settingspage.py").read_text()
        self.assertNotIn('"nmtui"', page)
        self.assertIn("wifisettings.fill(self)", page)
        klart = (ROOT / "live/config/includes.chroot/usr/local/bin/klart").read_text()
        self.assertIn('"Wi-Fi" + SEP + "inställning": ("klart", "settings", "Nätverk"),', klart)
        settings = (ROOT / "desktop/wifisettings.py").read_text()
        self.assertIn("Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD)", settings)
        self.assertIn("run_async(", settings)


if __name__ == "__main__":
    unittest.main()
