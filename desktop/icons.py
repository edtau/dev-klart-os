"""KLART's own pictures for folders and files in Utforskaren's grid.

Quiet on purpose: a folder is a soft grey-green shape with a thin edge, not a bright blue one.
The pictures are drawn from the same palette as the rest of KLART, so they follow light and dark.
"""
from pathlib import PurePath
import html

from palette import colors

KINDS = ("folder", "link", "file")
SHORT = 4  # Longest extension written on a file picture.


def label(name, kind):
    """The few letters on a file picture: its extension in capitals, or nothing."""
    if kind != "file":
        return ""
    suffix = PurePath(name).suffix[1:]
    return suffix[:SHORT].upper() if suffix.isalnum() else ""


def tint(dark):
    """Fill, edge, tab and text colours for the pictures."""
    c = colors(dark)
    if dark:
        return {"fill": "#2b3a40", "edge": "#7f949c", "tab": "#344850", "page": c["panel"], "text": c["muted"]}
    return {"fill": "#e3eaec", "edge": "#8a9ca3", "tab": "#d3dde0", "page": c["paper"], "text": c["dim"]}


def svg(kind, dark, letters=""):
    """A 48 × 48 picture as SVG text. kind is folder, link or file."""
    t = tint(dark)
    if kind == "folder":
        shape = (
            f'<path d="M6 13.5a3.5 3.5 0 0 1 3.5-3.5h9.2a3 3 0 0 1 2.2 1l2.6 2.8h15a3.5 3.5 0 0 1 3.5 3.5'
            f'v19.2a3.5 3.5 0 0 1-3.5 3.5H9.5A3.5 3.5 0 0 1 6 36.5z" fill="{t["tab"]}" stroke="{t["edge"]}" stroke-width="1.4"/>'
            f'<path d="M6 19.5a3 3 0 0 1 3-3h30a3 3 0 0 1 3 3v17a3.5 3.5 0 0 1-3.5 3.5h-29A3.5 3.5 0 0 1 6 36.5z" '
            f'fill="{t["fill"]}" stroke="{t["edge"]}" stroke-width="1.4"/>')
    else:
        shape = (
            f'<path d="M12.5 5.5h15.5l9.5 9.5v26a2.5 2.5 0 0 1-2.5 2.5h-22.5a2.5 2.5 0 0 1-2.5-2.5v-33'
            f'a2.5 2.5 0 0 1 2.5-2.5z" fill="{t["page"]}" stroke="{t["edge"]}" stroke-width="1.4"/>'
            f'<path d="M28 5.5v7a2.5 2.5 0 0 0 2.5 2.5h7" fill="{t["tab"]}" stroke="{t["edge"]}" stroke-width="1.4" '
            f'stroke-linejoin="round"/>')
        if kind == "link":  # A shortcut: the target may be a file or a folder.
            shape += (f'<path d="M19 33l9-9m-6.5 0h6.5v6.5" fill="none" stroke="{t["edge"]}" '
                      f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>')
        elif letters:
            size = 8.5 if len(letters) <= 3 else 7
            shape += (f'<text x="24" y="34" text-anchor="middle" font-family="Inter, sans-serif" font-weight="600" '
                      f'font-size="{size}" letter-spacing="0.4" fill="{t["text"]}">{html.escape(letters)}</text>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">{shape}</svg>'


class Pictures:
    """Pixbufs made once per kind, extension, size and theme."""

    def __init__(self, render):
        self.render = render  # (svg text, pixel size) -> pixbuf or None
        self.cache = {}

    def get(self, name, kind, dark, size):
        kind = kind if kind in KINDS else "file"
        letters = label(name, kind)
        key = (kind, letters, dark, size)
        if key not in self.cache:
            self.cache[key] = self.render(svg(kind, dark, letters), size)
        return self.cache[key]

    def forget(self):
        self.cache.clear()


def render_svg(text, size):
    """Pixbuf through gdk-pixbuf's SVG loader (librsvg). None if it is missing."""
    from gi.repository import GdkPixbuf, GLib
    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.set_size(size, size)
        loader.write(text.encode())
        loader.close()
        return loader.get_pixbuf()
    except GLib.Error:
        return None
