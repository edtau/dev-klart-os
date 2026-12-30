"""KLART's program set: one program per job, themed alike, no Thunar or Mousepad."""
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import palette  # noqa: E402

M = runpy.run_path(str(ROOT / "desktop/model.py"))
K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
D = runpy.run_path(str(ROOT / "scripts/desktop-deb"))
NEW = ("codium", "mypaint", "pencil2d", "pitivi")


class Programs(unittest.TestCase):
    def test_the_programs_klart_offers_are_installed(self):
        # Program in Utforskaren lists what is on the computer; these must be there from the start.
        depends = {d.strip() for d in D["DEPENDS"].split(",")}
        self.assertTrue(set(NEW) - {"codium"} <= depends)
        source = (ROOT / "desktop/settingspage.py").read_text()
        self.assertNotIn("PROGRAMS = (", source)  # Not listed twice, and no section with one switch:
        self.assertNotIn("def build_programs", source)  # Program is its own place in every side panel.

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
        # VSCodium first; Geany where an older installation still has it and no VSCodium.
        self.assertEqual(table["text/plain"], "codium.desktop;geany.desktop;")
        self.assertEqual(table["text/x-python"], "codium.desktop;geany.desktop;")
        self.assertEqual(table["audio/flac"], "mpv.desktop;")
        desktop = (ROOT / "packaging/klart-utforskaren.desktop").read_text()
        self.assertIn("Exec=klart files %f", desktop)
        self.assertIn("NoDisplay=true", desktop)
        self.assertIn("usr/share/applications/klart-utforskaren.desktop", D["EXTRA"])

    def test_qt_programs_take_the_gtk_theme(self):
        profile = (ROOT / "live/config/includes.chroot/etc/profile.d/klart.sh").read_text()
        self.assertIn("QT_QPA_PLATFORMTHEME=gtk3", profile)
        self.assertIn("qt5-gtk-platformtheme", D["DEPENDS"])

    def test_qt_programs_take_klarts_palette_through_qt5ct(self):
        session = (ROOT / "live/config/includes.chroot/usr/local/bin/klart-session").read_text()
        self.assertIn("export QT_QPA_PLATFORMTHEME=qt5ct", session)
        self.assertIn("libqt5ct.so", session)  # Only when the plugin is there.
        self.assertIn("qt5ct", D["DEPENDS"].split(", "))
        self.assertIn("qt5ct", (ROOT / "live/config/package-lists/klart.list.chroot").read_text().split())
        import subprocess
        subprocess.run(["sh", "-n", str(ROOT / "live/config/includes.chroot/usr/local/bin/klart-session")], check=True)


class Notes(unittest.TestCase):
    def test_super_n_starts_klart_anteckningar(self):
        call = Mock(return_value=0)
        with patch.dict(K["main"].__globals__, shelf=lambda name, **kw: None, hand_over=call):
            K["main"]("notes")
            call.assert_called_once_with(["/usr/bin/python3", "-B", "/usr/share/klart/notesapp.py"])
            K["main"]("notes", "/home/e/Anteckningar/B/A/S.md")
            self.assertEqual(call.call_args[0][0][-1], "/home/e/Anteckningar/B/A/S.md")

    def test_pages_are_found_by_name_in_search(self):
        page = K["note_page"]
        home = Path("/home/e")
        self.assertEqual(page("/home/e/Anteckningar/Jobb/Möten/Planering.md", home), "Planering  ·  anteckning i Jobb")
        self.assertEqual(page("/home/e/Anteckningar/Jobb/Möten/lista.txt", home), "lista  ·  anteckning i Jobb")
        for other in ("/home/e/Anteckningar/Jobb/Möten/.bilder/x.png", "/home/e/Anteckningar/Jobb/x.md",
                      "/home/e/Anteckningar/Jobb/Möten/bild.png", "/home/e/Dokument/x.md", "/home/e/AnteckningarX/a/b/c.md"):
            self.assertIsNone(page(other, home), other)

    def test_search_opens_pages_in_anteckningar(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            page = home / "Anteckningar/Bok/Avsnitt/Idé.md"
            page.parent.mkdir(parents=True)
            page.write_text("x")
            (home / "Dokument").mkdir()
            (home / "Dokument/brev.md").write_text("x")
            found = K["file_choices"](home, {"index_files": True}, {"XDG_CACHE_HOME": str(home / "cache")})
        self.assertEqual(found["Idé  ·  anteckning i Bok"], ("klart", "notes", str(page)))
        self.assertEqual(found["brev.md  ·  Dokument"][0], "xdg-open")

    def test_utforskaren_opens_a_given_folder(self):
        call = Mock(return_value=0)
        with patch.dict(K["main"].__globals__, hand_over=call, ask_desktop=lambda *args: False):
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


class VSCodium(unittest.TestCase):
    """KLART's code editor: VS Code from open source, telemetry off, KLART's colours."""

    def test_settings_follow_light_and_dark_and_keep_the_users_own(self):
        import json
        first = json.loads(M["codium_settings"]({"dark": False}, ""))
        self.assertEqual(first["workbench.colorTheme"], "KLART Dag")
        self.assertEqual(first["telemetry.telemetryLevel"], "off")
        self.assertEqual(first["editor.fontFamily"], "'JetBrains Mono', monospace")
        own = json.dumps({**first, "editor.fontSize": 18, "files.autoSave": "afterDelay"})
        dark = json.loads(M["codium_settings"]({"dark": True}, own))
        self.assertEqual(dark["workbench.colorTheme"], "KLART Natt")
        self.assertEqual((dark["editor.fontSize"], dark["files.autoSave"]), (18, "afterDelay"))
        chosen = json.dumps({"workbench.colorTheme": "Solarized Light"})
        self.assertEqual(json.loads(M["codium_settings"]({"dark": True}, chosen))["workbench.colorTheme"], "Solarized Light")
        self.assertIsNone(M["codium_settings"]({"dark": True}, '{ // a comment\n "a": 1 }'))
        self.assertIsNone(M["codium_settings"]({"dark": True}, "[1, 2]"))

    def test_themes_cover_the_editor_in_both_modes(self):
        for dark in (False, True):
            theme = palette.codium_theme(dark)
            c = palette.colors(dark)
            self.assertEqual(theme["name"], palette.CODIUM[dark])
            self.assertEqual(theme["colors"]["editor.background"], c["paper"])
            self.assertEqual(theme["colors"]["editor.foreground"], c["ink"])
            self.assertTrue(all(v.startswith("#") for v in theme["colors"].values()))
            self.assertGreaterEqual(len(theme["tokenColors"]), 8)
            # Nothing left in VSCodium's own blue: the banner and highlighted status items too.
            for key in ("banner.background", "statusBarItem.remoteBackground", "statusBarItem.prominentBackground"):
                self.assertIn(theme["colors"][key], (c["sel"], c["panel"]), key)
        first = __import__("json").loads(M["codium_settings"]({"dark": False}, ""))
        self.assertIs(first["editor.unicodeHighlight.nonBasicASCII"], False)  # å, ä, ö are letters.

    def test_a_colour_theme_reaches_vscodium_and_leaves_with_it(self):
        import json
        settings, own = M["codium_settings"], {"[Solarized Light]": {"editor.background": "#fdf6e3"}, "focusBorder": "#123456"}
        self.addCleanup(palette.use, "")
        palette.use("skog")
        first = json.loads(settings({"dark": True}, json.dumps({"workbench.colorCustomizations": own})))
        colours = first["workbench.colorCustomizations"]
        self.assertEqual(colours["[KLART Dag]"]["editor.background"], palette.LIGHT["paper"])
        self.assertEqual(colours["[KLART Natt]"]["editor.background"], palette.DARK["paper"])
        self.assertEqual({key: colours[key] for key in own}, own)  # The person's own stay.
        rules = first["editor.tokenColorCustomizations"]["[KLART Natt]"]["textMateRules"]
        self.assertIn(palette.code(True)["comment"], [rule["settings"]["foreground"] for rule in rules])
        palette.use("")
        back = json.loads(settings({"dark": True}, json.dumps(first)))
        self.assertEqual(back["workbench.colorCustomizations"], own)
        self.assertNotIn("editor.tokenColorCustomizations", back)
        palette.use("c64")
        self.assertNotIn("workbench.colorCustomizations", json.loads(settings({"dark": True, "app_theme": False}, "")))

    def test_libreoffice_gets_symbols_that_can_be_seen(self):
        """Dark symbols on a dark toolbar: in every dark colour theme its buttons were all but gone."""
        import tempfile
        import xml.etree.ElementTree as ET
        symbols = M["office_symbols"]
        self.assertEqual(symbols(False, ""), "")  # Light: KLART's own setting for everyone (klart.xcd) is right.
        first = symbols(True, "")
        self.assertEqual(ET.fromstring(first.encode()).findtext(".//value"), "sifr_dark")
        other = '<item oor:path="/org.openoffice.Setup/Product"><prop oor:name="ooSetupLastVersion" oor:op="fuse"><value>25.2</value></prop></item>'
        kept = first.replace("</oor:items>", other + "</oor:items>")
        day = symbols(False, kept)
        self.assertIn("<value>sifr</value>", day)
        self.assertIn(other, day)
        self.assertEqual(symbols(True, day), kept)
        ET.fromstring(day.encode())
        only = first.replace(first[first.index("<item"):first.index("</item>") + 7], other)
        self.assertIn(other, symbols(True, only))
        self.assertIn("<value>sifr_dark</value>", symbols(True, only))
        chosen = first.replace("sifr_dark", "colibre")
        self.assertEqual(symbols(True, chosen), chosen)  # Chosen in LibreOffice: theirs.
        with tempfile.TemporaryDirectory() as tmp:
            user = Path(tmp) / "user"
            for command, prefs in (("mypaint", {"dark": True, "app_theme": True}),
                                   ("/usr/bin/libreoffice", {"dark": True, "app_theme": False})):
                M["before_start"](command, prefs, user)
                self.assertFalse(user.exists())
            M["before_start"]("/usr/bin/libreoffice", {"dark": True, "app_theme": True}, user)
            self.assertEqual((user / "registrymodifications.xcu").read_text(), first)
        for name in ("desktop/widgets.py", "live/config/includes.chroot/usr/local/bin/klart"):
            self.assertIn("before_start(", (ROOT / name).read_text(), name)

    def test_klart_and_its_gtk_theme_are_square(self):
        import re
        import design
        for css in (ROOT / "desktop/klart.css", *sorted((ROOT / "applications").glob("*.css"))):
            text = design.css(css.read_text())
            # Round things, asked for: the small health button on Hem, and since KLART LUFT 2.0 the
            # windows' 5 px corners (decoration and title bar). Controls stay square.
            text = re.sub(r"button\.health-dot \{[^}]*\}", "", text)
            text = re.sub(r"(headerbar, \.titlebar|window\.csd > decoration|window\.csd\.background|window\.csd\.combined-header\.background|window\.csd\.quiet-header\.background|\.confirm \.paper) \{[^}]*\}", "", text)
            self.assertIsNone(re.search(r"radius:\s*[1-9]", text), css.name)
        self.assertRegex((ROOT / "desktop/klart.css").read_text(), r"button\.health-dot \{[^}]*border-radius: 50%")
        self.assertIn("border-radius: 0", (ROOT / "applications/chrome.css").read_text())

    def test_the_iso_gets_the_pinned_package_and_nothing_else(self):
        C = runpy.run_path(str(ROOT / "scripts/codium-deb"))
        version, digest = C["pinned"]()
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        # The same pin klart-store checks, so both download exactly one known file.
        self.assertEqual((version, digest), ("1.143.17232", "988330df203f4d2dbfb9ee0052a0356a27af7c0a2a7ff606424c531ae4a7b538"))
        import hashlib
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            good = b"codium"
            fetched = []

            def get(url, dest, data=good):
                fetched.append(url)
                Path(dest).write_bytes(data)
            ok = hashlib.sha256(good).hexdigest()
            deb = C["download"]("1.2.3", ok, cache, get)
            self.assertEqual(deb.read_bytes(), good)
            self.assertTrue(fetched[0].endswith("/1.2.3/codium_1.2.3_amd64.deb"))
            C["download"]("1.2.3", ok, cache, get)  # Cached and checked: no second download.
            self.assertEqual(len(fetched), 1)
            with self.assertRaises(ValueError):
                C["download"]("9.9.9", ok, cache, lambda url, dest: Path(dest).write_bytes(b"evil"))
            self.assertEqual(sorted(p.name for p in cache.iterdir()), ["codium_1.2.3_amd64.deb"])
