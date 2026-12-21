"""KLART's own symbols for folders and files in Utforskaren's grid.

As the design system (docs/DESIGN.md) asks: thin monochrome lines in the text colour, no fill,
no Mac-blue folders. They follow light and dark through the same palette as the rest of KLART.
"""
from pathlib import PurePath
import html

from palette import colors, mix

KINDS = ("folder", "link", "file")
PHOTOS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff")
# A photo in the grid (KLART LUFT mockup): a calm portrait card, the same size for every picture,
# cropped from the middle so a row reads as one even line. In a picture folder the pictures are the content.
PREVIEW_W, PREVIEW_H = 124, 186
PREVIEWS_PER_FOLDER = 400
PREVIEW_LIMIT = 40 * 1024 * 1024  # Larger files keep their symbol: reading them would be slow.


def is_photo(name, size):
    return PurePath(name).suffix.lower() in PHOTOS and 0 < size <= PREVIEW_LIMIT


def cover(width, height, box_w=None, box_h=None):
    """How to fill a box with a picture of width × height without stretching it:
    the size to scale it to, and where the box starts inside it. Returns (w, h, x, y)."""
    box_w, box_h = box_w or PREVIEW_W, box_h or PREVIEW_H
    if width <= 0 or height <= 0:
        return box_w, box_h, 0, 0
    scale = max(box_w / width, box_h / height)
    w, h = max(box_w, round(width * scale)), max(box_h, round(height * scale))
    return w, h, (w - box_w) // 2, (h - box_h) // 2


def caption(name, photo):
    """The text under an item in the grid. A photo is named like the mockup, without its extension;
    everything else keeps its full name so files that differ only by type stay apart."""
    if not photo:
        return name
    stem = PurePath(name).stem
    return stem if stem and PurePath(name).suffix.lower() in PHOTOS else name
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


# Utforskaren's Home: the folders everyone has, as quiet tinted cards (KLART LUFT mockup).
# Downloads and Desktop are ordinary folders there, among the user's own. The tint is only a hint:
# light mode is soft, dark mode almost monochrome.
ROLES = ("documents", "pictures", "music", "videos", "projects", "games")
TINTS = {  # The card: (light, dark).
    "documents": ("#e3ebf4", "#2c343b"), "pictures": ("#f2e9de", "#353230"),
    "music": ("#e5ede2", "#2e3530"), "videos": ("#e4e6eb", "#2f3238"),
    "projects": ("#ebebe8", "#33332f"), "games": ("#e8e6ec", "#322f37"),
}
FOLDERS = {  # The folder on the card and the symbol on it: (light, dark), each (folder, symbol).
    "documents": (("#b3c8e1", "#56769c"), ("#3c4650", "#9fb2c6")),
    "pictures": (("#dcc6a8", "#8e7151"), ("#4a443f", "#c2b19c")),
    "music": (("#bccdb5", "#59744f"), ("#3e4a40", "#a8baa2")),
    "videos": (("#bfc4cd", "#59616e"), ("#40444c", "#aeb4c0")),
    "projects": (("#cfcfcb", "#6f6f68"), ("#46463f", "#b5b5ad")),
    "games": (("#cbc6d3", "#665f73"), ("#443f4b", "#b3abbf")),
}
SYMBOLS = {  # Drawn on the folder's front, which spans 26–78 × 38–76 on the card.
    "documents": '<path d="M46 47h9l5 5v15h-14z"/><path d="M55 47v5h5M49 57h8M49 61h8"/>',
    "pictures": '<rect x="42" y="47" width="20" height="17" rx="1.5"/><path d="M42 61l6-5.5 4.5 4 4-3 5.5 4.5"/>'
                '<circle cx="56.5" cy="52" r="1.6"/>',
    "music": '<path d="M50 63.5V50l10-2.2v13.5"/><circle cx="47.5" cy="63.5" r="2.5"/><circle cx="57.5" cy="61.3" r="2.5"/>',
    "videos": '<rect x="42" y="50" width="20" height="14" rx="1.5"/><path d="M42 54.5h20M45 50l-2-4.5 18-1.5 1 4.5"/>'
              '<path d="M50.5 57v5l4-2.5z"/>',
    "projects": '<path d="M52 46l9 4.6v10l-9 4.8-9-4.8v-10zM43 50.6l9 4.6 9-4.6M52 55.2v10.2"/>',
    "games": '<path d="M45.5 51h13a4 4 0 0 1 3.9 4.9l-.9 4a2.6 2.6 0 0 1-4.5 1.1l-2-2.4h-6l-2 2.4'
             'a2.6 2.6 0 0 1-4.5-1.1l-.9-4a4 4 0 0 1 3.9-4.9z"/><path d="M47.5 54.5v3.6M45.7 56.3h3.6"/>'
             '<circle cx="56" cy="55.3" r=".9"/><circle cx="58.3" cy="57.4" r=".9"/>',
}


TILE_W, TILE_H = 104, 120  # A system folder's card: a taller card, the folder above its name.


def tile_svg(role, dark, title=""):
    """A card for a folder everyone has: a softly tinted rounded card with a hairline edge, a filled
    folder in the role's colour with a thin symbol in a deeper shade of it, and the name below.
    Light is soft, dark almost monochrome."""
    c = colors(dark)
    fill = TINTS[role][1 if dark else 0]
    folder, symbol = FOLDERS[role][1 if dark else 0]
    back = mix(folder, c["ink"], 0.08)  # The back and tab sit a shade deeper than the front.
    stroke = LINE.format(line=symbol)
    name = html.escape(title if len(title) <= 13 else title[:12].rstrip() + "…")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{TILE_W}" height="{TILE_H}" '
            f'viewBox="0 0 {TILE_W} {TILE_H}">'
            f'<rect x="0.5" y="0.5" width="{TILE_W - 1}" height="{TILE_H - 1}" rx="10" fill="{fill}" '
            f'stroke="{c["muted"]}" stroke-opacity="0.16"/>'
            f'<path d="M26 30.5a2.5 2.5 0 0 1 2.5-2.5h13.2a2.5 2.5 0 0 1 1.8.8l3.1 3.2h28.9a2.5 2.5 0 0 1 2.5 2.5'
            f'v8H26z" fill="{back}"/>'
            f'<rect x="26" y="36" width="52" height="40" rx="2.5" fill="{folder}"/>'
            f'<g {stroke}>{SYMBOLS[role]}</g>'
            f'<text x="{TILE_W / 2}" y="{TILE_H - 17}" text-anchor="middle" font-family="Inter, sans-serif" '
            f'font-size="12" fill="{c["ink"]}">{name}</text></svg>')


def role_of(path, special, home):
    """Which card a folder in Home gets, or None. special: role -> path from the XDG user dirs."""
    for role, folder in special.items():
        if folder is not None and path == folder:
            return role
    if path.parent == home and path.name in ("Projekt", "Projects"):
        return "projects"
    if path.parent == home and path.name in ("Spel", "Games"):
        return "games"
    return None
