"""The GTK window names its parts, so a desktop can restyle emu with its own style sheet."""
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / "emu/ui/gtk.py").read_text(encoding="utf-8")


def test_window_and_rows_have_stable_css_names():
    assert 'self.add_css_class("emu")' in SOURCE
    for name in ("count", "games", "favorite", "more", "play"):
        assert f'"{name}"' in SOURCE, name


def test_quiet_header_with_a_menu():
    assert "Adw.ViewSwitcher(" not in SOURCE  # Fetching and rescanning live in the menu.
    for text in ('"Hämta spel …"', '"Skanna om (F5)"', '"Spelbibliotek"', '"main-menu"', '"page-title"'):
        assert text in SOURCE, text
