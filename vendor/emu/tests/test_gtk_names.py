"""The GTK window names its parts, so a desktop can restyle emu with its own style sheet."""
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / "emu/ui/gtk.py").read_text(encoding="utf-8")


def test_window_and_rows_have_stable_css_names():
    assert 'self.add_css_class("emu")' in SOURCE
    for name in ("count", "games", "favorite", "more", "play"):
        assert f'"{name}"' in SOURCE, name


def test_quiet_header_with_a_menu():
    assert "Adw.ViewSwitcher(" not in SOURCE  # Fetching and rescanning live in the menu.
    for text in ('"Hämta spel …"', '"Skanna om (F5)"', '"Spelbibliotek"', '"main-menu"'):
        assert text in SOURCE, text


def test_the_header_names_the_window_and_holds_the_search():
    """As a desktop's own windows: the title in the header, the search behind its symbol there,
    opened by typing anywhere; no second title or search field in the page."""
    assert 'Adw.WindowTitle(title=_("Spelbibliotek")' in SOURCE
    assert "Gtk.SearchBar(child=self.library.search, key_capture_widget=self" in SOURCE
    assert '"find"' in SOURCE and "view.add_top_bar(self.searchbar)" in SOURCE
    assert '"page-title"' not in SOURCE and "right.append(self.search)" not in SOURCE
    assert '_("Hämta spel")' in SOURCE  # The title follows the page.


def test_every_new_word_has_its_english():
    from emu import i18n
    for text in ("Sök spel", "Hämta spel", "Spelbibliotek"):
        assert text in i18n.EN, text
