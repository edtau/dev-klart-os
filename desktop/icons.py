"""KLART's own symbols for folders and files in Utforskaren's grid.

As the design system (docs/DESIGN.md) asks: thin monochrome lines in the text colour, no fill,
no Mac-blue folders. They follow light and dark through the same palette as the rest of KLART.
"""
import html
import os

import palette
from palette import colors

KINDS = ("folder", "link", "file")
PHOTOS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff")
# A photo in the grid (KLART LUFT mockup): a calm portrait card, the same size for every picture,
# cropped from the middle so a row reads as one even line. In a picture folder the pictures are the content.
PREVIEW_W, PREVIEW_H = 124, 186
PREVIEWS_PER_FOLDER = 400  # And as many are kept in a tab, 27 MiB at most.
PREVIEW_LIMIT = 40 * 1024 * 1024  # Larger files keep their symbol: reading them would be slow.


def suffix(name):
    """The extension with its dot. As PurePath's, in a tenth of the time: asked for every file shown."""
    return os.path.splitext(name)[1]


def is_photo(name, size):
    return suffix(name).lower() in PHOTOS and 0 < size <= PREVIEW_LIMIT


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
    stem, end = os.path.splitext(name)
    return stem if stem and end.lower() in PHOTOS else name


def two_lines(name, widths, room):
    """A name too long for its cell on two lines, so that Budget 2027.ods is not Budge… 7.ods. widths
    gives each letter's width. The break comes after a space, a hyphen or a low line, or in the word
    where only that makes room for all of it. What still does not fit GTK shortens."""
    used = most = at = 0
    for n, letter in enumerate(name, 1):
        used += widths[letter]
        if used > room:
            break
        most = n
        if letter in " -_":
            at = n
    else:
        return name
    if "\n" in name or not most:
        return name
    if name[most] == " ":
        at = most
    if at != most:
        rest = sum(map(widths.__getitem__, name[most:]))
        if not at or rest <= room < rest + sum(map(widths.__getitem__, name[at:most])):
            at = most
    first, last = name[:at].rstrip(), name[at:].lstrip()
    return f"{first}\n{last}" if first and last else name


SHORT = 4  # Longest extension written on a file picture.


def label(name, kind):
    """The few letters on a file picture: its extension in capitals, or nothing."""
    if kind != "file":
        return ""
    letters = suffix(name)[1:]
    return letters[:SHORT].upper() if letters.isalnum() else ""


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
        key = (kind, letters, dark, size, palette.THEME)
        if key not in self.cache:
            self.cache[key] = self.render(svg(kind, dark, letters), size)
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


# Utforskaren's Home (KLART LUFT 2.0): the folders everyone has, under Systemmappar, drawn as the
# same thin, monochrome folder as every other folder (svg), with the name below. No coloured cards.
# Downloads and Desktop are ordinary folders there, among the user's own.
ROLES = ("documents", "pictures", "music", "videos", "projects", "games")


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


# Thin line glyphs on a 24 × 24 grid for side panels and the AI cards (KLART LUFT mockups):
# 1.5 px strokes in the secondary text colour, no fill, as the folder and file symbols.
GLYPHS = {
    "home": '<path d="M4 11l8-7 8 7v8.5a1.5 1.5 0 0 1-1.5 1.5H15v-6h-6v6H5.5A1.5 1.5 0 0 1 4 19.5z"/>',
    "lock": '<rect x="5.5" y="11" width="13" height="9"/><path d="M8.5 11V8a3.5 3.5 0 0 1 7 0v3"/>',
    "power": '<path d="M12 4v7"/><path d="M7.4 7.2a7 7 0 1 0 9.2 0"/>',
    "keys": '<rect x="3.5" y="7" width="17" height="10"/><path d="M7 10.5h1M10.5 10.5h1M14 10.5h1M17 10.5h0M8 14h8"/>',
    "download": '<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5M5 19.5h14"/>',
    "programs": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9"/>',
    "trash": '<path d="M5 7h14M10 4h4M7 7l1 13h8l1-13M10.5 10.5v6M13.5 10.5v6"/>',
    # Settings as sliders: the earlier rayed gear read as a sun (light mode).
    "settings": '<path d="M4 7h9M17 7h3M4 12h3M11 12h9M4 17h11M19 17h1"/><circle cx="15" cy="7" r="2"/>'
                '<circle cx="9" cy="12" r="2"/><circle cx="17" cy="17" r="2"/>',
    "doc": '<path d="M7 3.5h7l4 4v13H7z"/><path d="M14 3.5v4h4M9.5 12h6M9.5 15.5h6"/>',
    "note": '<path d="M9 17.5V6l10-2v11.5"/><circle cx="6.5" cy="17.5" r="2.5"/><circle cx="16.5" cy="15.5" r="2.5"/>',
    "film": '<rect x="3.5" y="5.5" width="17" height="13"/><path d="M3.5 9.5h17M3.5 14.5h17M8 5.5v4M16 5.5v4'
            'M8 14.5v4M16 14.5v4"/>',
    "gamepad": '<path d="M7 8h10a4 4 0 0 1 4 4.5l-.6 3a2.5 2.5 0 0 1-4.3 1.2L14.5 15h-5l-1.6 1.7a2.5 2.5 0 0 1-4.3-1.2'
               'l-.6-3A4 4 0 0 1 7 8z"/><path d="M8.5 10.5v3M7 12h3"/><circle cx="15.5" cy="11" r=".6"/><circle cx="17" cy="13" r=".6"/>',
    "folder": '<path d="M3.5 7a1.5 1.5 0 0 1 1.5-1.5h4.2l2 2H19a1.5 1.5 0 0 1 1.5 1.5v9A1.5 1.5 0 0 1 19 19.5H5'
              'A1.5 1.5 0 0 1 3.5 18z"/>',
    "drive": '<rect x="3.5" y="8" width="17" height="9"/><path d="M7 12.5h.01M11 12.5h6"/>',
    "back": '<path d="M14.5 6l-6 6 6 6"/>',
    "restore": '<path d="M9 6l-4 4 4 4"/><path d="M5 10h9a5 5 0 0 1 0 10h-4"/>',
    # Radera för alltid: the trash can with a cross in it, so it is not read as Papperskorg.
    "erase": '<path d="M4.5 6.5h15"/><path d="M9.5 6.5V4.5h5v2"/><path d="M6.5 6.5l1 13h9l1-13"/>'
             '<path d="M10 11l4 4M14 11l-4 4"/>',
    "forward": '<path d="M9.5 6l6 6-6 6"/>',
    "search": '<circle cx="10.5" cy="10.5" r="5.5"/><path d="M14.6 14.6l5 5"/>',
    "more": '<circle cx="6" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="18" cy="12" r="1"/>',
    "pencil": '<path d="M15.5 4.5l4 4L9 19l-5 1 1-5zM13.5 6.5l4 4"/>',
    "code": '<path d="M9 7l-5 5 5 5M15 7l5 5-5 5"/>',
    "picture": '<rect x="3.5" y="5" width="17" height="14"/><circle cx="9" cy="10" r="1.5"/>'
               '<path d="M3.5 16l5-4.5 4 3.5 3-2.5 5 4"/>',
    "sparkle": '<path d="M10 4l1.6 4.4L16 10l-4.4 1.6L10 16l-1.6-4.4L4 10l4.4-1.6zM17.5 14.5l.8 2.2 2.2.8-2.2.8'
               '-.8 2.2-.8-2.2-2.2-.8 2.2-.8z"/>',
}


def glyph_svg(name, dark, strong=False):
    """A 24 × 24 glyph as SVG text; strong uses the main text colour (the current place)."""
    c = colors(dark)
    stroke = LINE.format(line=c["ink"] if strong else c["muted"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
            f'<g {stroke}>{GLYPHS[name]}</g></svg>')
