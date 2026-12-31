"""KLART LUFT 2.0: the shared measures, the windows, Utforskaren's combined header and the theme
picker, checked where they are written."""
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import design  # noqa: E402
import palette  # noqa: E402


class Tokens(unittest.TestCase):
    def test_alla_program_takes_the_columns_there_is_room_for(self):
        # A new window (900 px, less the side panel), a sheet on a 32" screen, and narrow windows.
        self.assertEqual(design.programs(900 - design.SIDEBAR), (4, True))
        self.assertEqual(design.programs(design.WIDE - design.SIDEBAR_ROOMY, large=True), (6, True))
        self.assertEqual(design.programs(480), (2, True))
        self.assertEqual(design.programs(400), (2, False))  # The category above its programs.
        self.assertEqual(design.programs(100), (1, False))

    def test_the_measures_of_the_specification(self):
        self.assertEqual(design.TOKENS, {"radius": 5, "border": 1, "header": 44, "sidebar": 184, "row": 36,
                                         "content": 28, "space": 16, "vspace": 12, "section": 28,
                                         "icon": 16, "folder": 40, "target": 32})
        # A button is 32 px: its content, 5 px padding and 1 px border on each side.
        self.assertEqual(design.DERIVED["button_inner"] + 2 * 5 + 2 * design.BORDER, design.TARGET)
        self.assertEqual(design.DERIVED["glyph_inner"] + 2 * 3 + 2 * design.BORDER, design.TARGET)
        self.assertEqual(design.DERIVED["header_inner"] + 12, design.HEADER)

    def test_the_stylesheet_takes_every_measure_from_the_tokens(self):
        raw = (ROOT / "desktop/klart.css").read_text()
        used = set(re.findall(r"\$([a-z_]+)", raw))
        self.assertLessEqual(used, set(design.TOKENS) | set(design.DERIVED) | {"text_" + n for n in design.TYPE})
        for name in ("radius", "row", "content", "section", "vspace", "header_inner", "button_inner"):
            self.assertIn(name, used)
        css = design.css(raw)
        self.assertNotIn("$", css)
        self.assertIn("min-height: 36px", css)
        self.assertIn("border-radius: 5px;", css)
        widgets = (ROOT / "desktop/widgets.py").read_text()
        self.assertIn('design.css((HERE / "klart.css").read_text())', widgets)
        self.assertIn("return width, width", widgets)
        self.assertEqual(design.sidebar(), design.SIDEBAR)
        self.assertEqual(design.sidebar(roomy=True), design.SIDEBAR_ROOMY)
        self.assertGreater(design.sidebar(wide=True), design.SIDEBAR)  # C64 and Amiga: wider letters.
        for name in ("folder.py", "settingspage.py", "programspage.py", "keyspage.py"):
            code = (ROOT / "desktop" / name).read_text()
            self.assertRegex(code, r"side_panel\(side, win=(self\.)?win\)", name)
            self.assertNotRegex(code, r"side_panel\(side, \d+", name)

    def test_the_package_carries_the_tokens(self):
        self.assertIn('"design.py"', (ROOT / "scripts/desktop-deb").read_text())
        self.assertIn("usr/share/klart/design.py", (ROOT / "scripts/check-iso").read_text())


class Sheet(unittest.TestCase):
    """A maximised window on a big screen: a sheet in the middle instead of an empty middle."""

    def test_the_sheet_is_in_the_middle_and_almost_as_high_as_the_screen(self):
        self.assertEqual(design.sheet(2560, 1440, design.WIDE), (560, 28, 1440, 1384))
        self.assertEqual(design.sheet(2560, 1440, design.READ), (740, 28, 1080, 1384))
        for screen in ((1920, 1080), (2560, 1440), (3440, 1440), (3840, 2160)):
            for widest in (design.WIDE, design.READ):
                x, y, width, height = design.sheet(*screen, widest)
                self.assertLessEqual(abs(screen[0] - 2 * x - width), 1)
                self.assertEqual((screen[1] - 2 * y, width), (height, widest))
                self.assertGreater(height, .94 * screen[1])

    def test_big_screens_only(self):
        """32", 27" and 24" screens get the sheet, with the scale KLART gives them; laptops do not."""
        import display
        for width, mm, built_in, big in ((2560, 708, False, True), (3840, 708, False, True), (1920, 708, False, True),
                                         (2560, 597, True, True), (1920, 531, False, True), (1920, 294, True, False),
                                         (1366, 294, True, False), (1920, 344, True, False), (2880, 302, True, False)):
            wide = width / display.auto_scale(width, mm, built_in)
            self.assertEqual(wide >= design.BIG, big, (width, mm, wide))

    def test_the_text_takes_one_step_on_the_sheet_only(self):
        css = design.css((ROOT / "desktop/klart.css").read_text())
        larger = design.roomy(css)
        self.assertIn("window.roomy * { font-size: 15px; }", larger)  # Body text, 13 otherwise.
        self.assertIn("window.roomy textview.note text { font-size: 17px; }", larger)
        self.assertNotIn("$", larger)
        rules = [rule for rule in larger.split("}") if rule.strip()]
        self.assertTrue(all(name.strip().startswith("window.roomy ")
                            for rule in rules for name in rule.split("{")[0].split(",")))
        self.assertEqual(sum("font-size" in rule for rule in rules), len(re.findall(r"font-size: \d+px", css)))

    def test_every_window_with_the_combined_header_uses_it(self):
        for name in ("desktop/explorer.py", "desktop/notesapp.py", "desktop/aiwindow.py", "desktop/terminal.py",
                     "packaging/flow/gui.py"):
            code = (ROOT / name).read_text()
            self.assertEqual((code.count("CombinedHeader(self"), len(re.findall(r"\bSheet\(self, ", code))), (1, 1), name)
        for name in ("settingspage.py", "keyspage.py", "programspage.py"):
            self.assertIn("scroll(Column(", (ROOT / "desktop" / name).read_text(), name)


class Windows(unittest.TestCase):
    def test_thin_border_soft_shadow_small_corners_and_three_controls(self):
        import daylight
        rc = ET.parse(ROOT / "live/config/includes.chroot/etc/xdg/labwc/rc.xml")
        self.assertEqual(rc.findtext("theme/cornerRadius"), str(design.RADIUS))
        self.assertEqual(rc.findtext("theme/dropShadows"), "yes")
        self.assertEqual(rc.findtext("theme/titlebar/layout"), ":iconify,max,close")
        theme = daylight.labwc_theme(False)
        self.assertIn(f"border.width: {design.BORDER}\n", theme)
        self.assertIn("window.active.shadow.size:", theme)
        css = design.css((ROOT / "desktop/klart.css").read_text())
        self.assertRegex(css, r"window\.csd > decoration \{ border-radius: 5px;")
        self.assertIn("border-radius: 5px 5px 0 0;", css)  # The title bar's top corners.
        # Only windows are round: buttons, fields and menus stay square.
        rounded = re.findall(r"([^{}]+)\{[^}]*border-radius: [1-9][^}]*\}", css)
        for selectors in rounded:
            self.assertRegex(selectors.strip(), r"headerbar|decoration|window\.csd|health-dot", selectors)


class Header(unittest.TestCase):
    def test_utforskaren_has_one_combined_header_and_no_toolbar(self):
        explorer = (ROOT / "desktop/explorer.py").read_text()
        widgets = (ROOT / "desktop/widgets.py").read_text()
        self.assertIn('self.bar = mark(Gtk.HeaderBar(show_close_button=True), "combined")', widgets)
        # In the content, under an empty title bar: GTK hides a title bar in full screen.
        self.assertIn('empty = mark(box(), "no-titlebar")', widgets)
        self.assertIn("window.set_titlebar(empty)", widgets)
        self.assertIn("self.window.begin_move_drag(", widgets)
        self.assertIn("show_window_menu(event)", widgets)
        self.assertIn("CombinedHeader(self, start=[self.header_parts[0]], end=[self.header_parts[2]],", explorer)
        # The same header in KLART's other windows: Anteckningar, AI and Terminal.
        # A part that is hidden (Program's category list) still switches the header: each part
        # sits in a holder that is always shown.
        self.assertIn("holder = box()", explorer)
        # Program and Inställningar search as you type, behind the symbol until then.
        self.assertIn("page.finder.type(typed(event))", explorer)
        self.assertIn("page.ready()", explorer)
        for name in ("notesapp.py", "aiwindow.py", "terminal.py"):
            code = (ROOT / "desktop" / name).read_text()
            self.assertIn("CombinedHeader(self", code, name)
            self.assertNotIn('bar = add(page, box(space=6, cls="bar"))', code, name)
        # Tabs stand in the header too, with two or more, and then it drops the program's name.
        strip = (ROOT / "desktop/tabstrip.py").read_text()
        self.assertIn("book.set_show_tabs(False)", strip)
        self.assertIn("name.set_visible(not tabs)", strip)
        for code in (explorer, (ROOT / "desktop/terminal.py").read_text()):
            self.assertIn("self.strip = TabStrip(self.tabs, ", code)
            self.assertNotIn("set_show_tabs", code)
        self.assertNotIn("notebook >", (ROOT / "desktop/klart.css").read_text())
        # Anteckningar shows the page's name large and in its side panel: not a third time above.
        self.assertIn("place=False))", (ROOT / "desktop/notesapp.py").read_text())
        self.assertIn("if not self.show_place:", (ROOT / "desktop/widgets.py").read_text())
        folder = (ROOT / "desktop/folder.py").read_text()
        self.assertNotIn('cls="bar"', folder)
        self.assertIn("self.header = (start, self.place, end)", folder)
        # The address field and the search field wait until they are wanted.
        self.assertIn("self.search.set_no_show_all(True)", folder)
        self.assertIn('button("Sök här · Ctrl + F", self.find, icon="search")', folder)
        self.assertIn('self.place.add_named(self.address, "entry")', folder)
        self.assertIn('Place(app=T("Utforskaren"))', folder)
        self.assertNotIn('"side-title"', folder)  # The program's name is in the header.
        # Inställningar, Program and Papperskorg have no toolbar of their own either.
        for name in ("settingspage.py", "programspage.py", "trashpage.py"):
            code = (ROOT / "desktop" / name).read_text()
            self.assertNotIn('cls="bar"))\n        self.search', code, name)
            self.assertIn("self.header = (", code, name)
        self.assertIn('HeaderSearch("Sök inställning", "Sök inställning")', (ROOT / "desktop/settingspage.py").read_text())
        self.assertIn('HeaderSearch("Sök program", "Sök program")', (ROOT / "desktop/programspage.py").read_text())
        trash = (ROOT / "desktop/trashpage.py").read_text()
        self.assertNotIn('add(self, box(space=6, cls="bar"))', trash)
        self.assertIn("self.marked.set_visible(chosen > 0)", trash)
        for model in ("widgets.py", "model.py"):
            self.assertIn(":minimize,maximize,close", (ROOT / "desktop" / model).read_text())


class Refinement3(unittest.TestCase):
    def test_ai_has_no_cards_repeating_the_modes_in_the_header(self):
        code = (ROOT / "desktop/aiwindow.py").read_text()
        self.assertNotIn("guide-row", code)
        self.assertNotIn("guide-row", (ROOT / "desktop/klart.css").read_text())
        self.assertIn("self.guide_line.set_text(T(ai.GUIDE[self.mode]))", code)

    def test_terminal_can_be_discreetly_see_through(self):
        import model
        self.assertIs(model.DEFAULTS["terminal_glass"], False)
        for dark in (False, True):
            self.assertTrue(0.85 <= palette.TERMINAL_SEE_THROUGH[dark] < 1)
        code = (ROOT / "desktop/terminal.py").read_text()
        self.assertIn('mark(self, "see-through", P["terminal_glass"])', code)
        self.assertIn("row = Gtk.Overlay()", code)
        self.assertIn('"Genomskinlig terminal", "terminal_glass"', (ROOT / "desktop/settingspage.py").read_text())
        self.assertIn('"terminal_glass"', (ROOT / "desktop/widgets.py").read_text())


class Trash(unittest.TestCase):
    def test_a_list_in_a_side_panel_is_the_panel(self):
        """The pages in Anteckningar were white strips on the panel wherever there is no glass."""
        css = (ROOT / "desktop/klart.css").read_text()
        self.assertRegex(css, r"\.side list row \{[^}]*background: transparent;")

    def test_erasing_for_good_stands_apart_from_restoring(self):
        code = (ROOT / "desktop/trashpage.py").read_text()
        # In words, apart from Återställ, and a question that names the action.
        self.assertIn('button("Radera för alltid · Delete", self.delete)', code)
        self.assertIn('self.delete_button.get_style_context().add_class("erase-group")', code)
        self.assertNotIn("message(self.win, T(\"Radera", code)
        self.assertIn('"Radera för alltid"):', code)
        css = (ROOT / "desktop/klart.css").read_text()
        # What cannot be undone stands three spaces apart, under the list and in the question.
        self.assertIn(".erase-group { margin-left: $risk_gap; }", css)
        import design
        self.assertEqual(design.DERIVED["risk_gap"], 3 * design.SPACE)
        self.assertIn(".status button.erase-word:hover { background: alpha(@danger", css)
        widgets = (ROOT / "desktop/widgets.py").read_text()
        question = widgets[widgets.index("def confirm("):widgets.index("def launch(")]
        self.assertIn('mark(Gtk.Button(label=T(action)), "destructive-action")', question)
        # Avbryt quiet to the left, the warning alone to the right, the window's width between.
        self.assertLess(question.index('"secondary"'), question.index("add(buttons, box(), True)"))
        self.assertLess(question.index("add(buttons, box(), True)"), question.index('"destructive-action"'))
        self.assertIn("box(space=design.DERIVED[\"risk_gap\"])", (ROOT / "desktop/widgets.py").read_text())
        self.assertIn(".confirm button.secondary { background: transparent; border: $border solid @line;", css)
        # Avbryt has the focus and Enter means Avbryt; Esc closes without erasing.
        self.assertIn("return answered(dialog, page, cancel)", question)
        self.assertIn("dialog.set_default_response(Gtk.ResponseType.CANCEL)", question)
        shown = widgets[widgets.index("def answered("):widgets.index("def message(")]
        self.assertIn("first.grab_focus()", shown)
        self.assertIn("ok = dialog.run() == Gtk.ResponseType.OK", shown)

    def test_the_ai_says_what_to_do_when_it_cannot_start(self):
        """A failed start or download shows the way forward as buttons, not only a sentence."""
        import ai
        actions = ai.help_actions("klart-terminal")
        self.assertEqual([text for text, _c in actions], ["Försök igen", "Öppna AI-inställningar", "Visa logg"])
        self.assertIsNone(actions[0][1])
        self.assertEqual(actions[1][1], ("klart", "settings", "AI"))
        self.assertEqual(actions[2][1][:4], ("klart-terminal", "--hold", "journalctl", "--user"))
        import json
        en = json.loads((ROOT / "desktop/en.json").read_text())
        for text, _command in actions:
            self.assertIn(text, en)
        window = (ROOT / "desktop/aiwindow.py").read_text()
        failed = window[window.index("    def failed(self, err):"):window.index("    def switch(self, mode):")]
        self.assertIn("self.trouble(True)", failed)
        self.assertIn("self.trouble(True)  # Hämta stays", window)
        self.assertIn("self.trouble(False)", window[window.index("    def started("):window.index("    def failed(self, err):")])


class SideRows(unittest.TestCase):
    def test_a_disk_name_has_room_and_cut_rows_fade(self):
        css = (ROOT / "desktop/klart.css").read_text()
        self.assertIn(".side .drive-line button.glyph.eject { margin: 0;", css)
        self.assertIn("scrolledwindow.side-rows undershoot.bottom", css)
        # GTK draws undershoot over the whole scrolled area: the fade is held to a band at each edge,
        # or it greys the lowest rows (Hämta fler in Program) as if they were switched off.
        import re
        import design
        for edge in ("bottom", "top"):
            rule = re.search(r"scrolledwindow\.side-rows undershoot\.%s \{[^}]*\}" % edge, css).group(0)
            self.assertIn("background-size: 100% $fade; background-repeat: no-repeat;", rule)
            self.assertIn(f"background-position: {edge};", rule)
        self.assertEqual(design.DERIVED["fade"], design.ROW // 2)
        self.assertIn("background-size: 100% 18px;", design.css(css))
        self.assertIn('"drive-line"', (ROOT / "desktop/folder.py").read_text())
        self.assertIn('"side-rows"', (ROOT / "desktop/widgets.py").read_text())


class Symbols(unittest.TestCase):
    ASKED = re.compile(r"(?:icon=|glyph_image\()\"([a-z]+)\"")

    def test_every_symbol_a_program_asks_for_is_there_and_no_other(self):
        """Flow asks for one from outside desktop/: it was nearly left without its button."""
        import icons
        code = [path.read_text() for folder in ("desktop", "packaging") for path in sorted((ROOT / folder).rglob("*.py"))]
        self.assertEqual({name for text in code for name in self.ASKED.findall(text)}, set(icons.GLYPHS))

    def test_only_hem_has_a_symbol_in_a_side_panel(self):
        for path in sorted((ROOT / "desktop").glob("*.py")):
            for line in path.read_text().splitlines():
                if "side=True" in line and "icon=" in line and "def button" not in line:
                    self.assertIn('icon="home"', line, path.name)


class Type(unittest.TestCase):
    def test_five_text_sizes_and_a_dot(self):
        self.assertEqual(sorted(design.TYPE.values()), [9, 12, 13, 15, 18, 22])
        raw = (ROOT / "desktop/klart.css").read_text()
        # Every size in the stylesheet is one of them, written by name.
        self.assertEqual(re.findall(r"font-size: *[0-9.]+(?:px|pt|em)", raw), [])
        sizes = set(re.findall(r"font-size: *\$text_([a-z]+)", raw))
        self.assertEqual(sizes, set(design.TYPE))
        # The games library and the terminal's dot use the same sizes.
        import palette
        emu = palette.emu_css(False)
        for size in re.findall(r"font-size: *([0-9.]+)px", emu):
            self.assertIn(int(size), design.TYPE.values())
        self.assertIn('TERMINAL_CSS % design.TYPE["dot"]', (ROOT / "desktop/terminal.py").read_text())


class ThemePicker(unittest.TestCase):
    def test_one_list_and_the_palette_in_light_and_dark(self):
        self.assertEqual(palette.MOODS, ("lugn", "dampat", "ljusning", "pigg", "fokus", "ogonvila", "kvallsvila"))
        self.assertEqual(palette.LOOKS, ("", "grafit", "pastell", "skymning", "skog", "nordljus", "c64", "amiga"))
        self.assertEqual(set(palette.MOODS + palette.LOOKS), {"", *palette.THEMES})
        for key in palette.MOODS + palette.LOOKS:
            for dark in (False, True):
                svg = palette.preview_large_svg(key, dark, 300, 188)
                ET.fromstring(svg)
                c, flat = palette.theme_colours(key, dark)
                for colour in (c["paper"], c["panel"], c["accent"], c["ink"], flat):
                    self.assertIn(colour, svg)
        # One list with every palette once, so the feelings and the looks do not overlap.
        self.assertEqual(sorted(palette.PALETTES), sorted({"", *palette.THEMES}))
        self.assertEqual(len(palette.PALETTES), len(set(palette.PALETTES)))
        self.assertEqual(palette.PALETTES[0], "")
        settings = (ROOT / "desktop/settingspage.py").read_text()
        self.assertIn("def theme_picker(self):", settings)
        self.assertIn("for key in palette.PALETTES:", settings)
        self.assertNotIn('("Utseende och retro", palette.LOOKS)', settings)
        # Light or dark comes first, then the palette, then the picture. What the windows take from
        # it is with the other choices for windows, in Fönster.
        skrivbord = settings[settings.index("def build_desktop(self):"):settings.index('section("Läsläge")')]
        order = [skrivbord.index(part) for part in ('section("Utseende")', 'section("Färgtema")', "self.wallpaper_choice()")]
        self.assertEqual(order, sorted(order))
        windows = settings[settings.index("def build_windows(self):"):settings.index("def build_files(self):")]
        self.assertIn('section("Fönstrens yta")', windows)
        self.assertIn("tint.set_sensitive(not P[\"flat\"])", windows)
        for key in ("c64", "amiga", "kvallsvila"):
            self.assertTrue(palette.dark_only(key))
        self.assertFalse(palette.dark_only("grafit"))
        self.assertIn("max_children_per_line=2", settings)
        # Both sides of the palette, whatever the desktop shows now.
        self.assertIn("palette.preview_large_svg(key, dark, *PREVIEW)", settings)
        self.assertIn("for part, dark in ((self.theme_preview, False), (self.theme_preview_dark, True)):", settings)


if __name__ == "__main__":
    unittest.main()
