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


# Thin line glyphs on a 24 × 24 grid: 1.5 px strokes in the secondary text colour, no fill, as the
# folder and file symbols. Only what a word cannot say as fast: the way home, back and forward, Sök
# and Mer, and Spara som ljudfil in Flow. The other rows in a side panel are words alone.
GLYPHS = {
    "home": '<path d="M4 11l8-7 8 7v8.5a1.5 1.5 0 0 1-1.5 1.5H15v-6h-6v6H5.5A1.5 1.5 0 0 1 4 19.5z"/>',
    "download": '<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5M5 19.5h14"/>',
    "back": '<path d="M14.5 6l-6 6 6 6"/>',
    "forward": '<path d="M9.5 6l6 6-6 6"/>',
    "search": '<circle cx="10.5" cy="10.5" r="5.5"/><path d="M14.6 14.6l5 5"/>',
    "more": '<circle cx="6" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="18" cy="12" r="1"/>',
}


def glyph_svg(name, dark, strong=False):
    """A 24 × 24 glyph as SVG text; strong uses the main text colour (the current place)."""
    c = colors(dark)
    stroke = LINE.format(line=c["ink"] if strong else c["muted"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
            f'<g {stroke}>{GLYPHS[name]}</g></svg>')
