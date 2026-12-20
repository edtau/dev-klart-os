"""KLART's program set: one program per job, themed alike, no Thunar or Mousepad."""
from pathlib import Path
import re
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import palette  # noqa: E402

M = runpy.run_path(str(ROOT / "desktop/model.py"))
K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
D = runpy.run_path(str(ROOT / "scripts/desktop-deb"))
NEW = ("geany", "zim", "mypaint", "pencil2d", "pitivi")


class Programs(unittest.TestCase):
    def test_every_program_in_settings_is_installed(self):
        source = (ROOT / "desktop/settingspage.py").read_text()
        block = source[source.index("PROGRAMS = ("):source.index("\n)\n", source.index("PROGRAMS = ("))]
        commands = set(re.findall(r'\("[^"]+", "([a-z0-9-]+)"', block))
        depends = {d.strip() for d in D["DEPENDS"].split(",")}
        installed = depends | {"klart", "foot", "firefox-esr", "emu"}
        self.assertTrue(set(NEW) - {"zim"} <= commands)  # Zim starts through klart notes.
        self.assertEqual(commands - installed, set())

    def test_thunar_and_mousepad_are_gone_everywhere(self):
        for path in [*(ROOT / "desktop").glob("*.py"), ROOT / "live/config/includes.chroot/usr/local/bin/klart",
                     ROOT / "scripts/desktop-deb", ROOT / "packaging/labwc-mimeapps.list",
                     ROOT / "live/config/package-lists/klart.list.chroot",
                     *(ROOT / "live/config/includes.chroot/etc/xdg/labwc").iterdir()]:
            text = path.read_text().lower()
            self.assertNotIn("mousepad", text, path)
            self.assertNotIn("thunar", text, path)

    def test_files_open_in_the_right_program(self):
        table = dict(line.split("=", 1) for line in (ROOT / "packaging/labwc-mimeapps.list").read_text().splitlines()
                     if "=" in line)
        self.assertEqual(table["inode/directory"], "klart-utforskaren.desktop;")
        self.assertEqual(table["text/plain"], "geany.desktop;")
        self.assertEqual(table["text/x-python"], "geany.desktop;")
        self.assertEqual(table["audio/flac"], "mpv.desktop;")
        desktop = (ROOT / "packaging/klart-utforskaren.desktop").read_text()
        self.assertIn("Exec=klart files %f", desktop)
        self.assertIn("NoDisplay=true", desktop)
        self.assertIn("usr/share/applications/klart-utforskaren.desktop", D["EXTRA"])

    def test_qt_programs_take_the_gtk_theme(self):
        profile = (ROOT / "live/config/includes.chroot/etc/profile.d/klart.sh").read_text()
        self.assertIn("QT_QPA_PLATFORMTHEME=gtk3", profile)
        self.assertIn("qt5-gtk-platformtheme", D["DEPENDS"])


class Notes(unittest.TestCase):
    def test_notebook_is_made_once_and_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            folder = K["notebook"](home)
            self.assertEqual(folder, home / "Anteckningar")
            self.assertIn("name=Anteckningar", (folder / "notebook.zim").read_text())
            self.assertIn("====== Start ======", (folder / "Start.txt").read_text())
            (folder / "Start.txt").write_text("min egen")
            K["notebook"](home)
            self.assertEqual((folder / "Start.txt").read_text(), "min egen")

    def test_super_n_starts_zim_with_the_notebook(self):
        main = K["main"]
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(Path, "home", return_value=Path(tmp)), \
                patch.dict(main.__globals__, shelf=lambda name: None, program_style=lambda name: None), \
                patch("subprocess.call", return_value=0) as call:
            main("notes")
            call.assert_called_once_with(["zim", str(Path(tmp) / "Anteckningar")])

    def test_utforskaren_opens_a_given_folder(self):
        with patch("subprocess.call", return_value=0) as call:
            K["main"]("files", "/tmp")
            call.assert_called_once_with(["/usr/bin/python3", "-B", "/usr/share/klart/ui.py", "files", "/tmp"])
            K["main"]("trash")
            self.assertEqual(call.call_args[0][0][-1], "trash")


class Geany(unittest.TestCase):
    def test_scheme_uses_the_palette(self):
        for dark in (False, True):
            text = palette.geany_scheme(dark)
            c = palette.colors(dark)
            self.assertIn(f"default={c['ink']};{c['paper']};false;false", text)
            self.assertIn("[named_styles]", text)
            styles = dict(line.split("=", 1) for line in text.split("[named_styles]")[1].split() if "=" in line)
            for key, value in styles.items():
                if not value.startswith("#"):
                    self.assertIn(value, styles, f"{key} refers to an unknown style")

    def test_settings_follow_dark_mode_but_keep_the_users_font(self):
        prefs = M["DEFAULTS"].copy()
        first = M["geany_settings"](prefs, "")
        self.assertIn("[geany]\ncolor_scheme=klart.conf", first)
        self.assertIn("editor_font=JetBrains Mono 11", first)
        own = first.replace("JetBrains Mono 11", "Monospace 14") + "\n[search]\nfif_regexp=false\n"
        prefs["dark"] = True
        again = M["geany_settings"](prefs, own)
        self.assertIn("color_scheme=klart-mork.conf", again)
        self.assertNotIn("color_scheme=klart.conf", again)
        self.assertIn("editor_font=Monospace 14", again)
        self.assertIn("[search]\nfif_regexp=false", again)
        self.assertEqual(again.count("color_scheme="), 1)

    def test_ini_keys_adds_missing_group_after_other_groups(self):
        text = M["ini_keys"]("[tools]\nterminal_cmd=foot\n", "geany", {"a": "1"})
        self.assertEqual(text, "[tools]\nterminal_cmd=foot\n\n[geany]\na=1\n")
        self.assertEqual(M["ini_keys"]("[geany]\nb=2\n[x]\n", "geany", {"a": "1"}), "[geany]\nb=2\na=1\n[x]\n")


if __name__ == "__main__":
    unittest.main()
