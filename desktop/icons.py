"""KLART's own symbols for folders and files in Utforskaren's grid.

As the design system (docs/DESIGN.md) asks: thin monochrome lines in the text colour, no fill,
no Mac-blue folders. They follow light and dark through the same palette as the rest of KLART.
"""
from pathlib import PurePath
import html

from palette import colors, mix

KINDS = ("folder", "link", "file")
PHOTOS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff")
PREVIEW = 156  # Longest side of a photo in the grid: in a picture folder the pictures are the content.
PREVIEWS_PER_FOLDER = 400
PREVIEW_LIMIT = 40 * 1024 * 1024  # Larger files keep their symbol: reading them would be slow.


def is_photo(name, size):
    return PurePath(name).suffix.lower() in PHOTOS and 0 < size <= PREVIEW_LIMIT
SHORT = 4  # Longest extension written on a file picture.


def label(name, kind):
    """The few letters on a file picture: its extension in capitals, or nothing."""
    if kind != "file":
        return ""
    suffix = PurePath(name).suffix[1:]
    return suffix[:SHORT].upper() if suffix.isalnum() else ""


def tint(dark):
    """Line and letter colour: the palette's secondary text colour, 3:1 or more on glass."""
    line = colors(dark)["muted"]
    return {"line": line, "text": line}


LINE = 'fill="none" stroke="{line}" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"'


def svg(kind, dark, letters=""):
    """A 48 × 48 symbol as SVG text. kind is folder, link or file."""
    t = tint(dark)
    stroke = LINE.format(line=t["line"])
    if kind == "folder":
        shape = (f'<path d="M7 14a3 3 0 0 1 3-3h8.4a2.5 2.5 0 0 1 1.8.8l2.6 2.7h15.2a3 3 0 0 1 3 3v19'
                 f'a3 3 0 0 1-3 3H10a3 3 0 0 1-3-3z" {stroke}/>'
                 f'<path d="M7 19.5h34" {stroke}/>')
    else:
        shape = (f'<path d="M13 6h15l9 9v25.5a2.5 2.5 0 0 1-2.5 2.5h-21a2.5 2.5 0 0 1-2.5-2.5v-32'
                 f'a2.5 2.5 0 0 1 2.5-2.5z" {stroke}/>'
                 f'<path d="M28 6v6.5a2.5 2.5 0 0 0 2.5 2.5H37" {stroke}/>')
        if kind == "link":  # A shortcut: the target may be a file or a folder.
            shape += f'<path d="M19.5 33l8.5-8.5m-6 0h6v6" {stroke}/>'
        elif letters:
            size = 8 if len(letters) <= 3 else 6.8
            shape += (f'<text x="24.5" y="33.5" text-anchor="middle" font-family="Inter, sans-serif" '
                      f'font-weight="500" font-size="{size}" letter-spacing="0.5" fill="{t["text"]}">'
                      f'{html.escape(letters)}</text>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">{shape}</svg>'


class Pictures:
    """Pixbufs made once per kind, extension, size and theme. Tiles are keyed by role."""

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

    def tile(self, role, dark, title=""):
        key = ("tile", role, dark, title)
        if key not in self.cache:
            self.cache[key] = self.render(tile_svg(role, dark, title), (TILE_W, TILE_H))
        return self.cache[key]

    def forget(self):
        self.cache.clear()


def render_svg(text, size):
    """Pixbuf through gdk-pixbuf's SVG loader (librsvg). None if it is missing.
    size: pixels for a square picture, or (width, height)."""
    from gi.repository import GdkPixbuf, GLib
    width, height = size if isinstance(size, tuple) else (size, size)
    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.set_size(width, height)
        loader.write(text.encode())
        loader.close()
        return loader.get_pixbuf()
    except GLib.Error:
        return None


# Utforskaren's Home: the folders everyone has, as quiet coloured tiles with a thin symbol.
# The tint is only a hint; light mode is soft, dark mode almost monochrome.
ROLES = ("documents", "pictures", "music", "videos", "downloads", "desktop", "projects", "games")
TINTS = {
    "documents": ("#dfe7ee", "#2c343b"), "pictures": ("#eee5da", "#353230"),
    "music": ("#dfe8de", "#2e3530"), "videos": ("#e2e4ea", "#2f3238"),
    "downloads": ("#e1e8e9", "#2c3536"), "desktop": ("#e5e6e8", "#303336"),
    "projects": ("#e6e5e1", "#33332f"), "games": ("#e5e2ea", "#322f37"),
}
SYMBOLS = {
    "documents": '<path d="M27 26h10M27 30h10M27 34h6"/>',
    "pictures": '<rect x="24" y="24" width="16" height="13" rx="1.5"/><path d="M24 34l4.5-4 3.5 3 3-2.5 5 4"/>'
                '<circle cx="35.5" cy="27.5" r="1.4"/>',
    "music": '<path d="M30 36.5V25l8-1.8v11"/><circle cx="28" cy="36.5" r="2"/><circle cx="36" cy="34.2" r="2"/>',
    "videos": '<rect x="24" y="25" width="16" height="12" rx="1.5"/><path d="M30 28.5v5l4.3-2.5z"/>',
    "downloads": '<path d="M32 24v10M28 30.5l4 4 4-4M26 37.5h12"/>',
    "desktop": '<rect x="24" y="24.5" width="16" height="10.5" rx="1.2"/><path d="M29 38h6M32 35v3"/>',
    "projects": '<path d="M32 23.5l7 3.8v8l-7 3.9-7-3.9v-8zM25 27.3l7 3.8 7-3.8M32 31.1v8"/>',
    "games": '<path d="M26.5 27h11a3.5 3.5 0 0 1 3.4 4.3l-.8 3.4a2.2 2.2 0 0 1-3.8.9l-1.8-2.1h-5l-1.8 2.1'
             'a2.2 2.2 0 0 1-3.8-.9l-.8-3.4a3.5 3.5 0 0 1 3.4-4.3z"/><path d="M28 30v3M26.5 31.5h3"/>',
}


TILE_W, TILE_H = 112, 92  # A system folder's card: picture and name together.


def tile_svg(role, dark, title=""):
    """A card for a folder everyone has: a soft tinted rounded square, a filled folder with the
    folder's symbol, and the name inside the card. Light is soft, dark almost monochrome."""
    c = colors(dark)
    line, fill = c["muted"], TINTS[role][1 if dark else 0]
    body = mix(fill, line, 0.16)  # The folder: a shade of the card's own tint.
    stroke = LINE.format(line=line)
    name = html.escape(title if len(title) <= 14 else title[:13].rstrip() + "…")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{TILE_W}" height="{TILE_H}" '
            f'viewBox="0 0 {TILE_W} {TILE_H}">'
            f'<rect x="0.5" y="0.5" width="{TILE_W - 1}" height="{TILE_H - 1}" rx="10" fill="{fill}" '
            f'stroke="{line}" stroke-opacity="0.18"/>'
            f'<g transform="translate(24 -6)">'
            f'<path d="M15 21a2.5 2.5 0 0 1 2.5-2.5h7l2.2 2.4h19.8a2.5 2.5 0 0 1 2.5 2.5v19.6a2.5 2.5 0 0 1-2.5 2.5'
            f'h-29a2.5 2.5 0 0 1-2.5-2.5z" fill="{body}"/>'
            f'<g transform="translate(0 1)" {stroke}>{SYMBOLS[role]}</g></g>'
            f'<text x="{TILE_W / 2}" y="{TILE_H - 13}" text-anchor="middle" font-family="Inter, sans-serif" '
            f'font-size="12" fill="{c["ink"]}">{name}</text></svg>')


def role_of(path, special, home):
    """Which tile a folder in Home gets, or None. special: role -> path from the XDG user dirs."""
    for role, folder in special.items():
        if folder is not None and path == folder:
            return role
    if path.parent == home and path.name in ("Projekt", "Projects"):
        return "projects"
    if path.parent == home and path.name in ("Spel", "Games"):
        return "games"
    return None
