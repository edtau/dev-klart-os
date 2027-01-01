"""Every part of the desktop takes its colours from desktop/palette.py."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import palette  # noqa: E402
import icons  # noqa: E402

LAB = ROOT / "live/config/includes.chroot/etc/xdg/labwc"


def defines(path):
    return dict(re.findall(r"@define-color (\w+) (#[0-9a-f]{6});", path.read_text()))


class Palette(unittest.TestCase):
    def test_program_theme_uses_the_workspace_colours(self):
        for name, colours in (("gtk.css", palette.LIGHT), ("gtk-dark.css", palette.DARK)):
            found = defines(ROOT / "applications" / name)
            for key in ("paper", "ink", "panel", "line", "mark", "muted", "accent"):
                self.assertEqual(found[key], colours[key], (name, key))
            self.assertEqual(found["chosen"], colours["sel"], name)

    def test_title_bars_and_menus_use_the_palette(self):
        import daylight
        self.assertEqual((LAB / "themerc-override").read_text(), daylight.labwc_theme(False),
                         "Regenerate etc/xdg/labwc/themerc-override from daylight.labwc_theme(False)")
        dark = daylight.labwc_theme(True)
        self.assertIn(f"menu.items.bg.color: {palette.DARK['paper']}", dark)
        # KLART LUFT: no coloured title band; the title bar is part of the window.
        self.assertIn(f"window.active.title.bg.color: {palette.DARK['tabs']}", dark)
        self.assertIn(f"window.active.label.text.color: {palette.DARK['ink']}", dark)
        self.assertNotIn(palette.NAV, daylight.labwc_theme(False))

    def test_search_looks_like_the_rest(self):
        light = palette.fuzzel_args(False, "Sök   ", "Program, filer och inställningar")
        dark = palette.fuzzel_args(True, "Sök   ")
        options = dict(zip(light[::2], light[1::2]))
        # KLART LUFT: a surface that lets a little of the desktop through; text fully opaque.
        self.assertEqual(options["--background-color"], "fffffff0")
        self.assertEqual(options["--text-color"], palette.LIGHT["ink"][1:] + "ff")
        self.assertEqual(options["--selection-color"], palette.LIGHT["sel"][1:] + "ff")
        self.assertEqual(options["--font"], "Inter:size=12.5")
        self.assertEqual(options["--border-radius"], "0")  # Square, as every window.
        self.assertEqual(options["--line-height"], "32")  # Airy rows, refined mockup.
        self.assertIn("--no-icons", light)
        self.assertIn("--placeholder", light)
        self.assertNotIn("--placeholder", dark)
        self.assertIn(palette.DARK["paper"][1:] + "f0", dark)
        frosted = dict(zip(*[iter(palette.fuzzel_args(False, "Sök   ", glass=True))] * 2))
        self.assertEqual(frosted["--background-color"], "ffffffe0")
        sunset = dict(zip(*[iter(palette.fuzzel_args(False, "Sök   ", tint="#e8794a"))] * 2))
        self.assertEqual(sunset["--background-color"], palette.tinted(False, "#e8794a")["paper"][1:] + "f0")

    def test_lock_screen_and_terminal_are_dark_and_quiet(self):
        lock = palette.swaylock_args()
        self.assertEqual(lock[:2], ["-c", palette.DARK["paper"][1:]])
        self.assertEqual(len(lock[2:]) % 2, 0)
        foot = (ROOT / "desktop/foot.ini").read_text()
        self.assertIn("[colors]\nbackground=" + palette.TERMINAL["background"], foot)
        for key, value in palette.TERMINAL.items():
            self.assertIn(f"{key}={value}\n", foot)

    def test_workspace_css_has_no_stray_colours(self):
        css = (ROOT / "desktop/klart.css").read_text()
        stray = set(re.findall(r"#[0-9a-fA-F]{6}\b", css))
        self.assertEqual(stray, set(), "klart.css must use @palette names, not literal colours")


if __name__ == "__main__":
    unittest.main()


class NoMacButtons(unittest.TestCase):
    """KLART LUFT: monochrome controls on the right, never red/yellow/green traffic lights."""

    def test_gtk4_programs_get_klarts_three_buttons(self):
        """The game library showed Stäng alone, in a grey square. GTK 4 on Wayland without a
        portal reads where the buttons go from GSettings, so the photos need KLART's override
        installed as the ISO has it; the style sheet draws the glyphs with nothing behind them."""
        import palette
        tour = (ROOT / ".github/workflows/screenshots.yml").read_text()
        self.assertIn("20_klart.gschema.override /usr/share/glib-2.0/schemas/", tour)
        self.assertIn("glib-compile-schemas /usr/share/glib-2.0/schemas", tour)
        for dark in (False, True):
            css = palette.gtk4_css(dark)
            self.assertIn("windowcontrols > button > image { background: none;", css.replace(
                "windowcontrols > button, windowcontrols > button > image", "windowcontrols > button > image"))
            c = palette.tinted(dark)
            self.assertIn(f"windowcontrols > button:hover {{ background-color: {c['sel']};", css)
            self.assertIn("windowcontrols > button.close:hover", css)

    def test_window_controls_are_monochrome_and_on_the_right(self):
        import daylight
        import model
        rc = (ROOT / "live/config/includes.chroot/etc/xdg/labwc/rc.xml").read_text()
        self.assertIn("<layout>:iconify,max,close</layout>", rc)
        self.assertTrue(model.DECORATION.endswith("=:minimize,maximize,close"))
        lights = ("#ff5f57", "#febc2e", "#28c840", "#ff605c", "#ffbd44", "#00ca4e")
        for dark in (False, True):
            theme = daylight.labwc_theme(dark).lower()
            self.assertFalse([c for c in lights if c in theme])
            for line in theme.splitlines():
                if "button" in line and "image.color" in line:
                    self.assertIn(line.split(": ")[1], (palette.colors(dark)["ink"], palette.colors(dark)["dim"]))


class WallpaperTint(unittest.TestCase):
    """KLART LUFT: the wallpaper colours the surfaces a little; text and warnings never change."""

    def test_surfaces_take_a_hint_and_text_keeps_its_colour(self):
        for dark in (False, True):
            plain = palette.colors(dark)
            sunset = palette.tinted(dark, "#e8794a")
            self.assertEqual(palette.tinted(dark, None), plain)
            for name in ("ink", "accent", "dim", "muted", "warn", "danger", "mark"):
                self.assertEqual(sunset[name], plain[name])
            for name in palette.TINT:
                self.assertNotEqual(sunset[name], plain[name], name)
                a, b = palette._rgb(sunset[name]), palette._rgb(plain[name])
                self.assertLess(max(abs(x - y) for x, y in zip(a, b)), 14, "a hint, not a colour")

    def test_a_loud_wallpaper_never_gives_a_loud_window(self):
        for loud in ("#ff0000", "#00ff00", "#0000ff", "#ffffff", "#000000"):
            for dark in (False, True):
                for name in palette.TINT:
                    base = palette._rgb(palette.colors(dark)[name])
                    hint = palette._rgb(palette.tinted(dark, loud)[name])
                    spread = lambda c: max(c) - min(c)
                    self.assertLessEqual(spread(hint), spread(base) + 8, (loud, dark, name))

    def test_average_of_raw_pixels(self):
        self.assertEqual(palette.average(bytes([255, 0, 0, 0, 0, 255]), 3), "#800080")
        self.assertEqual(palette.average(bytes([10, 20, 30, 255]), 4), "#0a141e")

    def test_title_bars_follow_the_tint(self):
        import daylight
        theme = daylight.labwc_theme(False, "#e8794a")
        self.assertIn(f"window.active.title.bg.color: {palette.tinted(False, '#e8794a')['tabs']}", theme)


class Gtk4(unittest.TestCase):
    def test_libadwaita_programs_get_klart_colours_not_adwaita_blue(self):
        for dark in (False, True):
            css = palette.gtk4_css(dark, "#e8794a")
            self.assertTrue(css.startswith(palette.GTK4_MARK))
            c = palette.tinted(dark, "#e8794a")
            self.assertIn(f"--window-bg-color: {c['paper']};", css)
            self.assertIn(f"--accent-color: {c['mark']};", css)
            self.assertIn(f"--klart-sel: {c['sel']};", css)
            self.assertNotIn("#3584e4", css.lower())

    def test_plain_gtk4_programs_take_the_surfaces_too(self):
        """Ljud was white in every dark theme, the open tab's name white on it: GTK 4's own theme
        does not read the names, so the colours are given to its parts."""
        self.addCleanup(palette.use, "")
        palette.use("amiga")
        c, css = palette.colors(True), palette.gtk4_css(True)
        self.assertIn(f"window:not(.emu) {{ background-color: {c['panel']}; color: {c['ink']}; }}", css)
        self.assertIn(f"window:not(.emu) notebook > header > tabs > tab:checked {{ box-shadow: inset 0 -2px {c['mark']}; color: {c['ink']}; }}", css)
        self.assertRegex(css, r"window:not\(\.emu\) notebook > stack, [^{]*\{ background-color: " + c["paper"])
        self.assertIn(":not(.close):not(.minimize):not(.maximize)", css)  # The window's own three stay quiet.
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn('config / "gtk-4.0/settings.ini"', ui)

    def test_controls_in_gtk3_programs_are_not_left_to_adwaita(self):
        css = (ROOT / "applications/chrome.css").read_text()
        for part in ("entry", "check:checked", "switch:checked", "scale highlight", "treeview.view:selected",
                     "notebook > header.top > tabs > tab:checked", ".dim-label"):
            self.assertIn(part, css)
        self.assertNotIn("#", css.replace("#000", ""))  # Only the names each theme gives a colour.
        for theme in ("c64", "skog"):
            palette.use(theme)
            for name, dark in palette.GTK3_FILES:
                made = palette.gtk3_css(name, dark)
                self.assertIn(f"@define-color muted {palette.colors(dark)['muted']};", made)
                self.assertIn(f"@define-color accent {palette.strong(palette.colors(dark))};", made)
        palette.use("")
        office = (ROOT / "applications/gtk-office-dark.css").read_text()
        self.assertIn('@import url("gtk-dark.css");', office)

    def test_the_game_library_follows_the_mockup(self):
        css = palette.gtk4_css(False)
        self.assertIn("window.emu .navigation-sidebar .count { opacity: 0; }", css)
        self.assertIn("window.emu list.games { background: transparent;", css)
        # Star, play and the emulator menu show on the row in use or under the pointer.
        self.assertIn("window.emu list.games menubutton.more, window.emu list.games button.play", css)
        self.assertIn("{ opacity: 0; transition", css)
        self.assertIn("row:hover menubutton.more", css)
        # The title and the search sit in the header, as in KLART's own windows (emu 2fed8e6).
        self.assertIn("window.emu headerbar .title { font-size:", css)
        self.assertIn("window.emu searchbar > revealer > box { background: transparent;", css)
        self.assertNotIn("page-title", css)
        emu = (ROOT / "vendor/emu/emu/ui/gtk.py").read_text()
        self.assertIn('Adw.WindowTitle(title=_("Spelbibliotek")', emu)
        self.assertIn("Gtk.SearchBar(child=self.library.search, key_capture_widget=self", emu)
        opaque = palette.emu_css(False, glass=False)
        frosted = palette.emu_css(False, glass=True)
        self.assertIn(f"background-color: {palette.colors(False)['paper']};", opaque)
        self.assertIn("window.emu, window.emu .background { background-color: rgba(", frosted)
        self.assertNotIn("window.emu, window.emu .background { background-color: rgba(", opaque)
        import runpy
        wayfire = runpy.run_path(str(ROOT / "desktop/wayfire.py"))
        self.assertIn('app_id contains "edtau"', wayfire["GLASS_VIEWS"])
        # The names are emu's own, set in its GTK window (vendor/emu, tests/test_gtk_names.py).
        source = (ROOT / "vendor/emu/emu/ui/gtk.py").read_text()
        for name in ('add_css_class("emu")', '"count"', '"games"', '"favorite"', '"more"', '"play"'):
            self.assertIn(name, source)


class GlassContrast(unittest.TestCase):
    """Frosted glass keeps WCAG AA: text 4.5:1 and symbols 3:1 on the window layer, over the
    darkest and the lightest backdrop the blur can show."""

    @staticmethod
    def luminance(color):
        def channel(v):
            v /= 255
            return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        r, g, b = (channel(v) for v in palette._rgb(color))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    def ratio(self, a, b):
        high, low = sorted((self.luminance(a), self.luminance(b)), reverse=True)
        return (high + 0.05) / (low + 0.05)

    def test_text_and_symbols_on_glass_over_any_backdrop(self):
        for dark in (False, True):
            c, glass = palette.colors(dark), palette.GLASS[dark]
            for backdrop in ("#000000", "#ffffff", "#f05a2c", "#1c2226"):
                surface = palette.mix(backdrop, c["paper"], glass["window"])
                for name in ("ink", "muted", "dim", "accent"):
                    with self.subTest(dark=dark, backdrop=backdrop, text=name):
                        self.assertGreaterEqual(self.ratio(c[name], surface), 4.5)
                with self.subTest(dark=dark, backdrop=backdrop, symbol="icons"):
                    self.assertGreaterEqual(self.ratio(icons.tint(dark)["line"], surface), 3)

    def test_the_contrast_guard_keeps_text_readable_over_any_picture(self):
        """palette.guarded_alpha: frosted glass and the see-through terminal become only as
        see-through as the picture behind allows. Over black or white (the worst a picture can be),
        every theme's text and terminal colours keep AA on every layer, or what they have opaque."""
        self.assertEqual(palette.guarded_alpha(["#202a30"], "#ffffff", 0.5, ("#ffffff",)), 0.5)
        raised = palette.guarded_alpha(["#202a30"], "#ffffff", 0.2, ("#000000",))
        self.assertGreater(raised, 0.2)
        self.assertGreaterEqual(palette.contrast("#202a30", palette.mix("#000000", "#ffffff", raised)), 4.5)
        self.assertEqual(palette.extremes(bytes([0, 0, 0] * 60 + [255, 255, 255] * 60), 3), ("#000000", "#ffffff"))
        self.assertEqual(palette.extremes(b"", 3), palette.EXTREMES)
        try:
            for key in ("", *palette.THEMES):
                palette.use(key)
                for dark in (False, True):
                    c, layers = palette.colors(dark), palette.glass_layers(dark)
                    for layer, surface in (("window", "paper"), ("panel", "panel"), ("reading", "paper")):
                        self.assertGreaterEqual(layers[layer], palette.GLASS[dark][layer])
                        for backdrop in palette.EXTREMES:
                            seen = palette.mix(backdrop, c[surface], layers[layer])
                            for name in ("ink", "muted", "dim", "accent"):
                                with self.subTest(theme=key, dark=dark, layer=layer, backdrop=backdrop, text=name):
                                    self.assertGreaterEqual(palette.contrast(c[name], seen),
                                                            min(4.5, palette.contrast(c[name], c[surface])) - 1e-6)
                    t = palette.terminal(dark)
                    alpha = palette.terminal_alpha(dark, palette.TERMINAL_SEE_THROUGH[dark])
                    for backdrop in palette.EXTREMES:
                        seen = palette.mix(backdrop, "#" + t["background"], alpha)
                        for name in ["foreground"] + [f"regular{n}" for n in range(1, 8)]:
                            with self.subTest(theme=key, dark=dark, terminal=name, backdrop=backdrop):
                                own = palette.contrast("#" + t[name], "#" + t["background"])
                                self.assertGreaterEqual(palette.contrast("#" + t[name], seen), min(4.5, own) - 1e-6)
        finally:
            palette.use("")
        # Used where the layers are drawn: KLART's own CSS and the terminal, with the real picture.
        widgets = (ROOT / "desktop/widgets.py").read_text()
        self.assertIn('GLASS_CSS % palette.glass_layers(P["dark"], wallpaper_extremes())', widgets)
        terminal = (ROOT / "desktop/terminal.py").read_text()
        self.assertIn("palette.terminal_alpha(P[\"dark\"]", terminal)
        self.assertNotIn("GLASS[dark][\"window\"]", (ROOT / "desktop/palette.py").read_text())

    def test_the_window_in_use_stands_out_from_those_behind(self):
        """Where windows overlap, the active one has the deeper shadow and the firmer edge; the
        ones behind take the panel's quieter tone in their title, with text still readable."""
        import re
        import daylight
        css = (ROOT / "desktop/klart.css").read_text()
        active = re.search(r"window\.csd > decoration \{[^}]*\}", css).group(0)
        behind = re.search(r"window\.csd > decoration:backdrop \{[^}]*\}", css).group(0)
        strength = lambda rule: [float(x) for x in re.findall(r"alpha\(black, ([0-9.]+)\)", rule)]
        self.assertGreater(max(strength(active)), 2 * max(strength(behind)))
        self.assertIn("headerbar:backdrop, .titlebar:backdrop { background: @panel; }", css)
        try:
            for key in ("", *palette.THEMES):
                palette.use(key)
                for dark in (False, True):
                    theme = dict(line.split(": ", 1) for line in daylight.labwc_theme(dark).splitlines() if ": " in line)
                    with self.subTest(theme=key, dark=dark):
                        self.assertNotEqual(theme["window.active.title.bg.color"], theme["window.inactive.title.bg.color"])
                        self.assertGreaterEqual(palette.contrast(theme["window.inactive.label.text.color"],
                                                                 theme["window.inactive.title.bg.color"]), 4.5)
        finally:
            palette.use("")

    def test_reading_and_controls_are_more_opaque_than_the_window(self):
        for glass in palette.GLASS.values():
            self.assertGreater(glass["reading"], glass["window"])
            self.assertGreater(glass["control"], glass["window"])


class Evening(unittest.TestCase):
    """KLART's own dark, made to rest the eyes (docs/DESIGN.md, Mörkt läge)."""

    def tearDown(self):
        palette.use("")

    def test_text_is_crisp_without_glare(self):
        c = palette.DARK
        self.assertTrue(10 <= palette.contrast(c["ink"], c["paper"]) <= 12.5, "clear, and softer than in daylight")
        self.assertGreater(c["ink"][1:3], c["ink"][5:7], "a little more red than blue: warm, not white")
        for surface in ("paper", "panel", "tabs", "sel"):
            for text in ("ink", "muted", "dim", "accent"):
                with self.subTest(text=text, on=surface):
                    self.assertGreaterEqual(palette.contrast(c[text], c[surface]), 4.5)

    def test_header_and_side_panel_are_one_surface_and_the_page_is_lighter(self):
        c = palette.DARK
        light = {name: palette.luminance(c[name]) for name in ("panel", "tabs", "paper", "sel")}
        self.assertLess(palette.contrast(c["panel"], c["tabs"]), 1.03, "the eye sees no edge between them")
        self.assertLess(max(light["panel"], light["tabs"]), light["paper"])
        self.assertLess(light["paper"], light["sel"])
        self.assertGreaterEqual(light["panel"], palette.luminance("#121212"), "never black")
        for name in light:  # One blue-grey, in different lightness: no surface has a hue of its own.
            self.assertLessEqual(max(palette._rgb(c[name])) - min(palette._rgb(c[name])), 12, name)

    def test_what_is_picked_is_seen_without_an_accent_line(self):
        c = palette.DARK
        picked = palette.picked(c, True)
        self.assertGreaterEqual(palette.contrast(picked, c["paper"]), 1.45)
        self.assertGreater(palette.contrast(picked, c["paper"]), palette.contrast(c["sel"], c["paper"]))
        for text in ("ink", "muted"):
            self.assertGreaterEqual(palette.contrast(c[text], picked), 4.5, text)
        self.assertEqual("#" + palette.TERMINAL["selection-background"], picked)
        self.assertEqual(palette.codium_theme(True)["colors"]["editor.selectionBackground"], picked)
        for name, dark in (("gtk.css", False), ("gtk-dark.css", True)):
            self.assertEqual(defines(ROOT / "applications" / name)["picked"], palette.picked(palette.colors(dark), dark))
        self.assertIn("mix(@sel, @accent, 0.10)", palette.EVENING_CSS)  # The same in KLART's own lists.
        self.assertEqual(palette.picked(palette.LIGHT, False), palette.LIGHT["sel"])

    def test_only_klarts_own_dark_has_the_quiet_rules(self):
        self.assertEqual(palette.evening_css(False), "")
        css = palette.evening_css(True)
        self.assertIn(".section, .overview label.section, list.programs label.section { color: @muted;", css)
        # The tab in front stands on the page's surface: the panel's is the header's own here.
        self.assertIn(".tab.front, .switcher .blank { background: @paper; }", css)
        widgets = (ROOT / "desktop/widgets.py").read_text()
        self.assertIn('palette.evening_css(P["dark"]) + glassy', widgets)  # After klart.css, before the glass.
        for key in palette.THEMES:
            palette.use(key)
            self.assertEqual(palette.evening_css(True), "", key)
            self.assertEqual(palette.picked(palette.colors(True), True), palette.colors(True)["sel"], key)


class Themes(unittest.TestCase):
    """Colour themes to try (KLART_THEME): AA text on every surface, and back to KLART's own."""

    def tearDown(self):
        palette.use("")

    def test_text_reads_on_every_surface_of_every_theme(self):
        def ratio(_self, a, b):
            return GlassContrast.ratio(GlassContrast, a, b)
        for name in palette.THEMES:
            palette.use(name)
            for dark in (False, True):
                c = palette.colors(dark)
                for surface in ("paper", "panel", "tabs"):
                    for text in ("ink", "muted", "dim", "accent"):
                        with self.subTest(theme=name, dark=dark, text=text, on=surface):
                            self.assertGreaterEqual(ratio(self, c[text], c[surface]), 4.5)
                with self.subTest(theme=name, dark=dark, what="selection"):
                    self.assertGreaterEqual(ratio(self, c["ink"], c["sel"]), 4.5)
                    self.assertGreaterEqual(ratio(self, c["mark"], c["paper"]), 3)
                    self.assertGreaterEqual(ratio(self, "#ffffff", palette.NAV), 4.5)
                    self.assertGreaterEqual(ratio(self, c["paper"], c["danger"]), 4.4)

    def modes(self):
        for name in palette.PALETTES:
            palette.use(name)
            for dark in (True,) if palette.dark_only() else (False, True):
                yield name or "klart", dark, palette.colors(dark)

    def test_what_is_chosen_reads_as_well_as_the_rest(self):
        """The row you are on, and warnings: the quieter text on a marked row (a program's
        description, a count) and the word on a button that erases."""
        need = ((("muted", "accent"), ("sel", "paper", "panel", "tabs"), 4.5), (("dim",), ("sel",), 3),
                (("danger",), ("paper", "panel"), 4.5), (("warn", "mark"), ("paper", "panel"), 3))
        for name, dark, c in self.modes():
            for texts, surfaces, least in need:
                for text in texts:
                    for surface in surfaces:
                        with self.subTest(theme=name, dark=dark, text=text, on=surface):
                            self.assertGreaterEqual(palette.contrast(c[text], c[surface]), least)
            with self.subTest(theme=name, dark=dark, what="a marked row can be told from the others"):
                self.assertGreaterEqual(palette.contrast(c["sel"], c["paper"]), 1.15)
            with self.subTest(theme=name, dark=dark, what="GTK 4's buttons and links"):
                self.assertGreaterEqual(palette.contrast(palette.strong(c), c["paper"]), 4.5)

    def test_every_terminal_colour_and_all_code_can_be_read(self):
        for name, dark, c in self.modes():
            values = palette.terminal(dark)
            for key in [f"{kind}{n}" for kind in ("regular", "bright") for n in range(8)]:
                if dark and key == "regular0":  # Black: what lies behind a colour, as in htop.
                    continue
                with self.subTest(theme=name, dark=dark, terminal=key):
                    self.assertGreaterEqual(palette.contrast("#" + values[key], "#" + values["background"]), 4.45)
            for what, colour in palette.code(dark).items():
                for surface in ("paper", "panel"):
                    with self.subTest(theme=name, dark=dark, code=what, on=surface):
                        self.assertGreaterEqual(palette.contrast(colour, c[surface]), 4.5)

    def test_a_theme_reaches_the_terminal_and_search_and_goes_back(self):
        standard = dict(palette.LIGHT), palette.NAV, palette.SANS
        self.assertTrue(palette.use("c64"))
        self.assertEqual(palette.colors(False)["paper"], "#2e2c9b")
        self.assertEqual(palette.terminal(True)["background"], "2e2c9b")
        self.assertEqual(palette.terminal(True)["regular3"], "edf171")
        args = palette.fuzzel_args(False, "Sök")
        self.assertEqual(args[args.index("--font") + 1], "JetBrains Mono:size=12.5")
        self.assertTrue(palette.dark_only())
        import daylight
        self.assertTrue(daylight.wants_dark({"appearance": "light"}, None))
        palette.use("lugn")
        self.assertFalse(palette.dark_only())
        self.assertFalse(palette.use("okänt"))
        self.assertEqual(palette.THEME, "")
        self.assertEqual((palette.LIGHT, palette.NAV, palette.SANS), standard)
        for theme in palette.THEMES.values():
            self.assertEqual(len(theme["light"]), len(palette.NAMES))
            self.assertEqual(len(theme.get("dark", theme["light"])), len(palette.NAMES))
            self.assertEqual(len(theme.get("ansi", "x" * 16)), 16)

    def test_a_choice_in_installningar(self):
        """theme in the preferences, a picture of each theme, and KLART_THEME still wins."""
        import os
        import model
        self.assertEqual(model.DEFAULTS["theme"], "")
        for key in ("", *palette.THEMES):
            self.assertTrue(model.valid("theme", key))
            svg = palette.preview_svg(key, False)
            self.assertTrue(svg.startswith("<svg") and svg.endswith("</svg>"))
        self.assertFalse(model.valid("theme", "matrix"))
        self.assertIn(palette.THEMES["c64"]["light"][0], palette.preview_svg("c64", False))
        self.assertIn(palette.THEMES["lugn"]["dark"][0], palette.preview_svg("lugn", True))
        self.assertIn(palette.LIGHT["paper"], palette.preview_svg("", False))
        palette.choose("fokus")
        self.assertEqual(palette.THEME, "fokus")
        os.environ["KLART_THEME"] = "c64"
        try:
            palette.choose("fokus")
            self.assertEqual(palette.THEME, "c64")
        finally:
            del os.environ["KLART_THEME"]
        palette.choose("")
        self.assertEqual(palette.THEME, "")

    def test_the_themes_for_a_feeling_keep_to_the_research(self):
        """docs/FARGTEMAN.md: the mood themes come first in Inställningar, each says what it is for
        in both languages, and their colours do what the research behind them says."""
        import colorsys
        import json
        en = json.loads((ROOT / "desktop/en.json").read_text())
        self.assertEqual(set(palette.MOODS) - set(palette.THEMES), set())
        for key in palette.MOODS:
            mood = palette.THEMES[key]["mood"]
            self.assertIn(mood, en)
            self.assertIn(palette.THEMES[key]["name"], en)

        def hue(color):
            r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
            h, _l, s = colorsys.rgb_to_hls(r, g, b)
            return h * 360, s
        for key in palette.MOODS:
            for dark in (False, True):
                palette.use(key)
                accent, strength = hue(palette.colors(dark)["accent"])
                with self.subTest(theme=key, dark=dark):
                    # Red raises arousal most and does not help focus: no mood theme leads with it.
                    self.assertFalse(accent < 15 or accent > 345, f"{key} accent is red")
        ratio = GlassContrast.ratio
        palette.use("dampat")
        for dark in (False, True):
            c = palette.colors(dark)
            # Half KLART's contrast and next to no colour, still AA.
            self.assertTrue(4.5 <= ratio(GlassContrast, c["ink"], c["paper"]) < 10)
            self.assertLess(max(hue(c[n])[1] for n in ("paper", "ink", "panel", "line")), .15)
        palette.use("kvallsvila")
        self.assertTrue(palette.dark_only())
        for name, color in palette.colors(True).items():
            r, b = int(color[1:3], 16), int(color[5:7], 16)
            with self.subTest(colour=name):
                self.assertLessEqual(b, r * .8, "Kvällsvila has no blue")
        palette.use("ljusning")
        self.assertGreater(GlassContrast.luminance(palette.colors(False)["paper"]), .95)
        settings = (ROOT / "desktop/settingspage.py").read_text()
        self.assertIn("picker.words = ", settings)  # And so does Sök inställning, in the list itself.
        self.assertIn("def theme_button(self, key):", settings)
        # Sök finds them by feeling ("stress", "sömn") and opens Inställningar at Färgtema.
        klart = (ROOT / "desktop/entries.py").read_text()
        self.assertIn('("klart", "settings", "Skrivbord", "Färgtema")', klart)
        line = klart[klart.index('"Färgtema" + SEP'):].split("\n")[0]
        for word in ("stress", "oro", "trött", "nedstämd", "fokus", "sömn"):
            self.assertIn(word, line)
        self.assertIn("efter hur du mår: stress, oro, trött, nedstämd, fokus, sömn", en)
        self.assertIn("def scroll_to(self, child, tries):", settings)

    def test_the_modern_looks_are_easy_on_the_eyes(self):
        """docs/FARGTEMAN.md, Moderna teman: never pure white or black, so light text does not
        bleed (halation) and dark text is not as hard as print under a lamp; text at least AAA
        (7:1) on the page and at most about KLART's own; a dark page no darker than Material's
        #121212; and a name in English."""
        import json
        en = json.loads((ROOT / "desktop/en.json").read_text())
        ratio = GlassContrast.ratio
        for key in ("grafit", "pastell", "skymning", "skog"):
            self.assertIn(key, palette.LOOKS)
            self.assertIn(palette.THEMES[key]["name"], en)
            self.assertNotIn("mood", palette.THEMES[key])
            palette.use(key)
            for dark in (False, True):
                c = palette.colors(dark)
                with self.subTest(theme=key, dark=dark):
                    self.assertNotIn(c["paper"], ("#ffffff", "#000000"))
                    self.assertNotIn(c["ink"], ("#ffffff", "#000000"))
                    self.assertTrue(7 <= ratio(GlassContrast, c["ink"], c["paper"]) <= 15)
                    if dark:
                        self.assertGreaterEqual(GlassContrast.luminance(c["paper"]),
                                                GlassContrast.luminance("#121212"))

    def test_other_gtk3_programs_follow_a_theme(self):
        """A GTK theme per colour theme, never a user gtk.css: that would sit above KLART's own CSS
        in its windows and stay there in every running program after the theme changed."""
        import model
        palette.use("nordljus")
        self.assertEqual(palette.gtk_theme_name(), "KLART-nordljus")
        css = palette.gtk3_css("gtk-dark.css", True)
        self.assertTrue(css.startswith(palette.GTK3_MARK))
        self.assertIn('@import url("file:///usr/share/themes/KLART/gtk-3.0/gtk-dark.css");', css)
        self.assertIn("@define-color paper #121829;", css)
        self.assertIn("@define-color chosen #243058;", css)
        prefs = dict(model.DEFAULTS, dark=True)
        self.assertIn("gtk-theme-name=KLART-nordljus", model.gtk_settings(prefs))
        self.assertEqual(model.app_environment("ristretto", prefs)["GTK_THEME"], "KLART-nordljus:dark")
        self.assertEqual(model.app_environment("libreoffice", prefs)["GTK_THEME"], "KLART-nordljus:office-dark")
        palette.use("")
        self.assertIn("gtk-theme-name=KLART\n", model.gtk_settings(dict(model.DEFAULTS)))
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn('self.write_gtk_themes(xdg.data() / "themes")', ui)
        self.assertNotIn('config / "gtk-3.0/gtk.css"', ui)
        self.assertIn('"glass", "theme"}:', ui)
        # The theme before the colours: a program that styles once (AI, Anteckningar) got
        # KLART's own colours under the theme's type.
        widgets = (ROOT / "desktop/widgets.py").read_text()
        body = widgets[widgets.index("def style():"):]
        self.assertLess(body.index('palette.choose(P["theme"])'), body.index("colors().items()"))
        settings = (ROOT / "desktop/settingspage.py").read_text()
        self.assertIn('section("Färgtema")', settings)
        self.assertIn("self.win.app.change(theme=k)", settings)
