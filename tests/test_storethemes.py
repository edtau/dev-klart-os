"""The store's programs in KLART's look, without taking anyone's own choice away."""
from pathlib import Path
import os
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import catalog  # noqa: E402
import palette  # noqa: E402
import storethemes as st  # noqa: E402

# How each program in the store gets KLART's look. A new program in the store needs a line here.
HOW = {
    "thunderbird": "gtk", "zathura": "own", "keepassxc": "qt", "gimp": "own", "inkscape": "gtk",
    "krita": "own", "blender": "own", "audacity": "own", "obs": "qt", "git": "none",
    "supertuxkart": "none", "xarchiver": "gtk", "disks": "gtk4", "godot": "own",
    "flow": "own",  # Native KLART widgets and palette, just like Anteckningar.
    "flutter": "none",  # No window of its own: it works in KLART Terminal and VSCodium, already KLART's.
    "unity": "none", "spark": "none",  # Unity draws everything itself, and has its own light and dark.
    "lmms": "none",  # Its own dark look. KLART only tells it where its sounds are.
    "chromium": "none",  # A tool for web development, in Chrome's own look; Firefox is KLART's browser.
}


class Coverage(unittest.TestCase):
    def test_every_store_program_is_accounted_for(self):
        self.assertEqual(set(HOW), {offer.key for offer in catalog.STORE})

    def test_gtk_programs_get_the_klart_theme_when_started_from_klart(self):
        import runpy
        model = runpy.run_path(str(ROOT / "desktop/model.py"))
        prefs = {"app_theme": True, "dark": False}
        for key, how in HOW.items():
            if how == "gtk" and key != "disks":
                self.assertEqual(model["app_environment"](f"/usr/bin/{catalog.BY_KEY[key].command}", prefs),
                                 {"GTK_THEME": "KLART"}, key)


class Files(unittest.TestCase):
    def test_only_installed_programs_get_files(self):
        config, data = Path("/c"), Path("/d")
        prefs = {"dark": False}
        self.assertEqual(st.files(prefs, None, config, data, lambda c: False), [])
        every = st.files(prefs, None, config, data, lambda c: True, ["4.3"])
        paths = {str(p) for p, _make in every}
        for expected in ("/c/zathura/klart-colors", "/c/zathura/zathurarc", "/c/keepassxc/keepassxc.ini",
                         "/c/audacity/audacity.cfg", "/c/obs-studio/global.ini", "/d/krita/color-schemes/KLART.colors",
                         "/c/kritarc", "/c/GIMP/3.0/gimprc", "/c/blender/4.3/scripts/startup/klart_theme.py",
                         "/c/godot/editor_settings-4.8.tres", "/c/pitivi/pitivi.conf"):
            self.assertIn(expected, paths)
        for _path, make in every:
            self.assertIsInstance(make(""), str)


def ratio(a, b):
    """WCAG contrast between two colours."""
    def luminance(color):
        values = [v / 255 for v in palette._rgb(color)]
        r, g, b = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in values)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    light, darker = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + 0.05) / (darker + 0.05)


class Qt(unittest.TestCase):
    def test_the_palette_has_every_colour_role_in_klarts_colours(self):
        for dark in (False, True):
            text = st.qt_palette(dark)
            c = palette.colors(dark)
            rows = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
            self.assertEqual(set(rows), {"active_colors", "inactive_colors", "disabled_colors"})
            for row in rows.values():
                colors = [v.strip() for v in row.split(",")]
                self.assertEqual(len(colors), 21)
                self.assertTrue(all(len(v) == 9 and v.startswith("#ff") for v in colors), colors)
            active = [v.strip()[3:] for v in rows["active_colors"].split(",")]
            self.assertEqual("#" + active[12], c["sel"])  # Highlight: KLART's, not Qt's blue.
            self.assertEqual("#" + active[10], c["panel"])  # Window.
            self.assertGreaterEqual(ratio("#" + active[0], "#" + active[10]), 7)

    def test_a_thin_klart_shell_for_qt_from_the_same_tokens(self):
        """qt_style: KLART's colours and measures as a Qt style sheet, referenced from qt5ct.conf."""
        import design
        import re
        for dark in (False, True):
            sheet, c = st.qt_style(dark), palette.colors(dark)
            self.assertIn(f"selection-background-color: {c['sel']}", sheet)
            self.assertIn(f"QTabBar::tab:selected {{ color: {c['ink']}; border-bottom: 2px solid {c['mark']}; }}", sheet)
            self.assertIn(f"min-height: {design.DERIVED['button_inner']}px", sheet)
            colours = set(re.findall(r"#[0-9a-f]{6}", sheet.lower()))
            self.assertLessEqual(colours, {v.lower() for v in c.values()})  # Only KLART's own colours.
            self.assertEqual(sheet.count("{"), sheet.count("}"))
            # No pure black or white of the shell's own: only where the palette itself has it (KLART's
            # own light page is white; the newer palettes never are).
            own = {v.lower().lstrip("#") for v in c.values()}
            values = {v.strip()[3:].lower() for row in st.qt_palette(dark).splitlines() if "=" in row
                      for v in row.split("=", 1)[1].split(",")}
            self.assertFalse(values & ({"000000", "ffffff"} - own))
        made = st.qtct("", "/c/qt5ct/colors/KLART.conf", style="/c/qt5ct/qss/KLART.qss")
        self.assertIn("stylesheets=/c/qt5ct/qss/KLART.qss\n", made)
        self.assertNotIn("stylesheets=", st.qtct("", "/x"))

    def test_qtct_is_written_only_while_it_is_klarts(self):
        made = st.qtct("", "/c/qt5ct/colors/KLART.conf")
        self.assertTrue(made.startswith(st.QT_MARK))
        self.assertIn("color_scheme_path=/c/qt5ct/colors/KLART.conf", made)
        self.assertIn("custom_palette=true", made)
        self.assertIn("standard_dialogs=gtk3", made)  # GTK's file dialogs, in KLART's theme.
        self.assertIn('general="Inter,10', made)
        self.assertEqual(st.qtct(made, "/x"), st.qtct("", "/x"))  # KLART's own: rewritten.
        own = "[Appearance]\nstyle=Windows\n"
        self.assertEqual(st.qtct(own, "/x"), own)  # Saved in qt5ct: theirs.
        self.assertIn(",400,", st.qtct("", "/x", qt6=True))  # Qt 6 writes font weights its own way.

    def test_qt_files_only_when_qt5ct_or_qt6ct_is_there(self):
        config, data = Path("/c"), Path("/d")
        paths = {str(p) for p, _m in st.files({"dark": True}, None, config, data, lambda c: c == "qt5ct")}
        self.assertEqual(paths, {"/c/qt5ct/colors/KLART.conf", "/c/qt5ct/qss/KLART.qss", "/c/qt5ct/qt5ct.conf"})
        self.assertIn("qt6ct", catalog.BY_KEY["obs"].packages)


class QuietFirstStart(unittest.TestCase):
    def test_audacity_whats_new_stays_away_unless_turned_back_on(self):
        self.assertIn("ShowSplashScreen=0", st.audacity("", False))
        kept = "[GUI]\nShowSplashScreen=1\nTheme=light\n"
        self.assertIn("ShowSplashScreen=1", st.audacity(kept, False))

    def test_audacity_first_start_gets_its_version_so_the_choice_survives(self):
        made = st.audacity("", False, (3, 7, 3))
        self.assertIn("[Version]\nMajor=3\nMinor=7\nMicro=3", made)
        later = "[GUI]\nTheme=light\nShowSplashScreen=0\n[Version]\nMajor=3\nMinor=6\nMicro=0\n"
        self.assertIn("Minor=6", st.audacity(later, False, (3, 7, 3)))  # Audacity's own upgrade, untouched.
        self.assertNotIn("[Version]", st.audacity("", False, None))
        import tempfile
        with tempfile.NamedTemporaryFile("w", delete=False) as status:
            status.write("Package: audacity\nStatus: install ok installed\nVersion: 3.7.3+dfsg-1\n\n"
                         "Package: blender\nVersion: 4.3.2+dfsg-2\n")
        self.assertEqual(st.deb_version("audacity", status.name), (3, 7, 3))
        self.assertEqual(st.deb_version("gimp", status.name), None)
        self.assertEqual(st.deb_version("blender", status.name), None)  # Named there, but not installed.
        with patch.object(Path, "read_bytes", side_effect=AssertionError("the list was read again")):
            self.assertEqual(st.deb_version("audacity", status.name), (3, 7, 3))  # Until dpkg changes it.
        Path(status.name).write_text("Package: audacity\nStatus: deinstall ok config-files\nVersion: 3.7.3+dfsg-1\n")
        os.utime(status.name, ns=(1, 1))
        self.assertEqual(st.deb_version("audacity", status.name), None)  # Removed, its settings left.
        Path(status.name).unlink()
        self.assertEqual(st.deb_version("audacity", status.name), None)

    def test_inkscape_welcome_off_until_inkscape_stores_its_own(self):
        import xml.etree.ElementTree as ET
        root = ET.fromstring(st.inkscape("", False))
        options = next(g for g in root.findall("group") if g.get("id") == "options")
        self.assertEqual([g.get("enabled") for g in options.findall("group") if g.get("id") == "boot"], ["0"])
        own = st.inkscape(st.inkscape("", False).replace('enabled="0"', 'enabled="1"'), True)
        self.assertIn('enabled="1"', own)
        self.assertNotIn('enabled="0"', own)

    def test_blender_splash_only_at_the_very_first_start(self):
        code = st.blender_startup(False)
        self.assertIn('"userpref.blend"', code)
        self.assertIn("show_splash = False", code)
        compile(code, "klart_theme.py", "exec")


class Firefox(unittest.TestCase):
    def test_profiles_from_profiles_ini(self):
        import tempfile
        with tempfile.TemporaryDirectory() as base:
            mozilla = Path(base)
            (mozilla / "abcd.default-esr").mkdir()
            (mozilla / "profiles.ini").write_text(
                "[Install4F96D1932A9F858E]\nDefault=abcd.default-esr\n\n[Profile0]\nName=default-esr\nIsRelative=1\n"
                "Path=abcd.default-esr\n\n[Profile1]\nName=borta\nIsRelative=1\nPath=finns-inte\n\n"
                "[Profile2]\nName=ut\nIsRelative=1\nPath=../../etc\n\n[General]\nStartWithLastProfile=1\n")
            self.assertEqual(st.firefox_profiles(mozilla), [mozilla / "abcd.default-esr"])
            self.assertEqual(st.firefox_profiles(mozilla / "ingen"), [])
            paths = {str(p.relative_to(mozilla)) for p, _m in
                     st.files({"dark": False}, None, Path("/c"), Path("/d"), lambda c: c == "firefox-esr", mozilla=mozilla)}
            self.assertEqual(paths, {"abcd.default-esr/chrome/userChrome.css", "abcd.default-esr/user.js"})

    def test_userchrome_has_both_palettes_square_corners_and_stays_out_of_the_way(self):
        css = st.userchrome("")
        self.assertTrue(css.startswith(st.FIREFOX_MARK))
        self.assertIn(palette.colors(False)["paper"], css)
        self.assertIn("@media (prefers-color-scheme: dark)", css)
        self.assertIn(palette.colors(True)["paper"], css)
        self.assertIn("--tab-border-radius: 0px", css)
        self.assertIn("Inter", css)
        self.assertEqual(css.count("{"), css.count("}"))
        own = "/* mitt eget */\n#nav-bar { display: none }\n"
        self.assertEqual(st.userchrome(own), own)

    def test_userjs_block_is_kept_up_to_date_and_nothing_else_changes(self):
        made = st.firefox_userjs('user_pref("browser.startup.page", 3);\n')
        self.assertIn('"toolkit.legacyUserProfileCustomizations.stylesheets", true', made)
        self.assertIn('"browser.tabs.inTitlebar", 0', made)
        self.assertIn('user_pref("browser.startup.page", 3);', made)
        self.assertEqual(st.firefox_userjs(made), made)
        self.assertEqual(made.count(st.USERJS_START), 1)


class ThunderbirdAndMpv(unittest.TestCase):
    def test_thunderbird_gets_the_same_look_and_its_own_title_bar_setting(self):
        css = st.userchrome("", app="thunderbird")
        self.assertIn("--spaces-bg-color", css)
        self.assertEqual(css.count("{"), css.count("}"))
        self.assertNotIn("--spaces-bg-color", st.userchrome(""))
        js = st.firefox_userjs("", "thunderbird")
        self.assertIn('"mail.tabs.drawInTitlebar", false', js)
        self.assertNotIn("browser.tabs.inTitlebar", js)

    def test_mpv_block_and_the_rest_of_the_file(self):
        made = st.mpv("volume=70\n", False)
        self.assertIn("osd-font='Inter'", made)
        self.assertIn("osc-layout=bottombar", made)
        self.assertTrue(made.endswith("volume=70\n"))  # The person's own lines come after and win.
        self.assertEqual(st.mpv(made, True), made)
        paths = {str(p) for p, _m in st.files({"dark": False}, None, Path("/c"), Path("/d"), lambda c: c == "mpv")}
        self.assertEqual(paths, {"/c/mpv/mpv.conf"})


class MyPaint(unittest.TestCase):
    def test_follows_light_and_dark_and_keeps_the_rest(self):
        import json
        self.assertIs(json.loads(st.mypaint("", False))["ui.dark_theme_variant"], False)
        kept = json.loads(st.mypaint('{"ui.dark_theme_variant": true, "input.device_mode": "screen"}', False))
        self.assertEqual(kept, {"ui.dark_theme_variant": False, "input.device_mode": "screen"})
        self.assertIs(json.loads(st.mypaint("{}", True))["ui.dark_theme_variant"], True)
        self.assertEqual(st.mypaint("{trasig", True), "{trasig")


class Choices(unittest.TestCase):
    """A choice the person made in the program itself is never overwritten."""

    def test_keepassxc(self):
        self.assertIn("ApplicationTheme=classic", st.keepassxc(""))
        self.assertIn("ApplicationTheme=classic", st.keepassxc("[GUI]\nApplicationTheme=auto\nHideMenubar=false\n"))
        own = "[GUI]\nApplicationTheme=dark\n"
        self.assertEqual(st.keepassxc(own), own)
        kept = st.keepassxc("[General]\nConfigVersion=2\n\n[GUI]\nHideMenubar=true\n")
        self.assertIn("ConfigVersion=2", kept)
        self.assertIn("HideMenubar=true", kept)
        self.assertEqual(kept.count("[GUI]"), 1)

    def test_audacity_follows_light_and_dark_but_not_a_chosen_theme(self):
        self.assertIn("Theme=dark", st.audacity("", True))
        self.assertIn("Theme=light", st.audacity("[GUI]\nTheme=dark\n", False))
        own = "[GUI]\nTheme=high-contrast\nShowSplashScreen=1\n"
        self.assertEqual(st.audacity(own, True), own)  # Their theme and their choice of welcome window.

    def test_obs_krita_gimp(self):
        self.assertIn("Theme=com.obsproject.System", st.obs(""))
        own = "[Appearance]\nTheme=com.obsproject.Rachni\n"
        self.assertEqual(st.obs(own), own)
        self.assertIn("Theme=KLART", st.kritarc("[theme]\nTheme=Krita dark\n"))
        own = "[theme]\nTheme=Breeze\n"
        self.assertEqual(st.kritarc(own), own)
        self.assertEqual(st.gimprc(""), '(theme "Default")\n(theme-color-scheme light)\n(show-welcome-dialog no)\n')
        # A first start: the installed version as the last run, so GIMP's Welcome stays away.
        self.assertEqual(st.gimprc("", True, (3, 0, 4)), '(theme "Default")\n(theme-color-scheme dark)\n'
                         '(config-version "3.0.4")\n(show-welcome-dialog no)\n')
        # OBS: no auto-configuration wizard at first start; a global.ini OBS wrote stays as it is.
        self.assertIn("[General]\nFirstRun=true", st.obs(""))
        self.assertNotIn("FirstRun", st.obs("[General]\nLanguage=sv-SE\n"))
        dark = st.gimprc('(icon-theme "Symbolic")\n(theme "System")\n(theme-color-scheme light)\n', True)
        self.assertEqual(dark, '(icon-theme "Symbolic")\n(theme "Default")\n(theme-color-scheme dark)\n')
        own = '(theme "Compact")\n(theme-color-scheme gray)\n'
        self.assertEqual(st.gimprc(own, False), own)

    def test_pitivi_follows_light_and_dark(self):
        conf = ("[effect-library]\nfavourite-effects = \n\t\n\n[user-interface]\nprefs-dialog-width = 600\n"
                "use-dark-theme = True\n\n[viewer]\ndocked = True\n")
        light = st.pitivi(conf, False)
        self.assertIn("use-dark-theme=False\n", light)
        self.assertNotIn("use-dark-theme = True", light)
        self.assertIn("favourite-effects = \n\t\n", light)
        self.assertIn("[viewer]\ndocked = True\n", light)
        self.assertEqual(st.pitivi("", True), "[user-interface]\nuse-dark-theme=True\n")

    def test_godot_editor_in_klart_colours_light_or_dark(self):
        light = st.godot("", False)
        self.assertTrue(light.startswith('[gd_resource type="EditorSettings" format=3]\n\n[resource]\n'))
        self.assertIn('interface/theme/color_preset = "Custom"', light)
        self.assertIn("interface/theme/corner_radius = 0", light)
        self.assertIn("interface/theme/contrast = -0.08", light)
        dark = st.godot(light, True)
        self.assertIn("interface/theme/contrast = 0.2", dark)
        self.assertEqual(dark.count("interface/theme/color_preset"), 1)
        # Godot's own file: other settings and sections stay where they are.
        own = ('[gd_resource type="EditorSettings" load_steps=2 format=3]\n\n[ext_resource type="Script" id="1"]\n\n'
               '[resource]\ninterface/editor/editor_language = "sv"\ninterface/theme/color_preset = "Default"\n'
               'text_editor/theme/highlighting/symbol_color = Color(0.67, 0.78, 1, 1)\n')
        mine = st.godot(own, False)
        self.assertTrue(mine.startswith('[gd_resource type="EditorSettings" load_steps=2 format=3]\n\n[ext_resource'))
        self.assertIn('interface/editor/editor_language = "sv"\ninterface/theme/color_preset = "Custom"\n', mine)
        self.assertIn("text_editor/theme/highlighting/symbol_color = Color(0.67, 0.78, 1, 1)\n", mine)
        # A theme the person set up in Godot stays.
        for theirs in ('interface/theme/color_preset = "Solarized (Dark)"\n',
                       'interface/theme/preset = "Black (OLED)"\n',
                       'interface/theme/color_preset = "Custom"\ninterface/theme/corner_radius = 4\n'):
            text = st.GODOT_HEADER + theirs
            self.assertEqual(st.godot(text, True), text)

    def test_inkscape_uses_klart_gtk_theme_light_or_dark(self):
        light = st.inkscape("", False)
        self.assertIn('gtkTheme="KLART"', light)
        self.assertIn('preferDarkTheme="0"', light)
        dark = st.inkscape(light, True)
        self.assertIn('preferDarkTheme="1"', dark)
        own = st.INKSCAPE_EMPTY.replace("</inkscape>", '<group id="theme" gtkTheme="Adwaita" /></inkscape>')
        self.assertEqual(st.inkscape(own, True), own)
        self.assertEqual(st.inkscape("<broken", True), "<broken")
        kept = st.inkscape(st.INKSCAPE_EMPTY.replace("</inkscape>", '<group id="tools" x="1" /></inkscape>'), False)
        self.assertIn('<group id="tools" x="1" />', kept)

    def test_pencil2d_opens_with_room_to_draw(self):
        first = st.pencil2d("")
        raw = bytes(int(part, 16) for part in first.split("(")[1].split(")")[0].split("\\x")[1:])
        self.assertEqual(raw[:8], bytes.fromhex("01d9d0cb00010000"))  # What Qt looks for, and version 1.0.
        self.assertEqual(int.from_bytes(raw[16:20], "big") + 1, 1180)
        self.assertEqual(len(raw), 46)
        own = "[General]\nFps=24\n"
        self.assertEqual(st.pencil2d(own), own)  # Only before the first start.

    def test_blender_version_from_dpkg(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", delete=False) as f:
            f.write("Package: blender-data\nVersion: 4.3.2+dfsg-2\n\nPackage: blender\nStatus: install ok installed\n"
                    "Version: 4.3.2+dfsg-2\nDepends: x\n\nPackage: gimp\nVersion: 3.0.4-3\n")
        self.assertEqual(st.blender_versions(f.name), ["4.3"])
        self.assertEqual(st.blender_versions("/does/not/exist"), [])

    def test_zathura_includes_klart_once_and_first(self):
        once = st.zathurarc("set guioptions none\n")
        self.assertTrue(once.startswith("include klart-colors\n"))
        self.assertEqual(st.zathurarc(once), once)


class Colours(unittest.TestCase):
    def test_zathura_and_krita_use_the_palette(self):
        for dark in (False, True):
            c = palette.colors(dark)
            z = st.zathura_colors(dark)
            self.assertIn(f'set default-bg "{c["panel"]}"', z)
            self.assertIn("set recolor false", z)  # The document keeps its own colours.
            k = st.krita_colors(dark)
            r, g, b = palette._rgb(c["paper"])
            self.assertIn(f"[Colors:View]\nBackgroundNormal={r},{g},{b}", k)
            self.assertIn("Name=KLART", k)

    def test_blender_script_compiles_and_never_breaks_blender(self):
        for dark in (False, True):
            code = st.blender_startup(dark)
            compile(code, "klart_theme.py", "exec")
            self.assertIn("def register():", code)
            self.assertIn("except (AttributeError, IndexError, TypeError, ValueError):", code)
            self.assertIn("roundness = 0.0", code)  # Square, as KLART.


if __name__ == "__main__":
    unittest.main()
