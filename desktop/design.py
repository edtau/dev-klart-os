"""KLART LUFT 2.0: the shared measures of every KLART window, in one place.

Logical pixels at 100 % scaling. GTK multiplies them by the display's scale, and text follows the
font scaling, so nothing here works against the accessibility settings. klart.css writes them as
$name (design.css replaces them before GTK reads the file), and Python code takes them from here:
no window, panel or picture repeats a number of its own.
"""
import re

TOKENS = {
    "radius": 5,     # Window corner radius.
    "border": 1,     # Window border.
    "header": 44,    # The combined header: title, navigation and window controls in one row.
    "sidebar": 184,  # Side panel width.
    "row": 36,       # Side panel row height.
    "content": 28,   # Padding around the main content.
    "space": 16,     # Standard horizontal spacing.
    "vspace": 12,    # Standard vertical spacing.
    "section": 28,   # Space before a major section.
    "icon": 16,      # Small symbols, as beside the side panel's words.
    "folder": 40,    # Folder and file symbols in Utforskaren.
    "target": 32,    # The least size of anything to click or tap.
}

# Förfining 3: five text sizes and a dot, so the hierarchy is read at a glance. Weight and colour
# do the rest: a section is body size in bold accent, a header's title caption size in semibold.
TYPE = {
    "caption": 12,   # Notes, status, group names, the header's title.
    "body": 13,      # Everything else: rows, buttons, settings.
    "reading": 15,   # Text to read or write at length: notes, AI, hints.
    "heading": 18,   # A dialog's or a guide's heading.
    "title": 22,     # A page's title: the section in Inställningar, the page in Anteckningar.
    "dot": 9,        # The small ● beside a changed or important setting.
}

NARROW = 440  # A window narrower than this has room for its place or for a search in the header, not both.

RADIUS, BORDER, HEADER = TOKENS["radius"], TOKENS["border"], TOKENS["header"]
SIDEBAR, ROW, CONTENT = TOKENS["sidebar"], TOKENS["row"], TOKENS["content"]
SPACE, VSPACE, SECTION = TOKENS["space"], TOKENS["vspace"], TOKENS["section"]
ICON, FOLDER, TARGET = TOKENS["icon"], TOKENS["folder"], TOKENS["target"]

# Measures made from the tokens, for CSS, which cannot calculate. A button's content is the target
# less its padding (5 and 6 px) and border (1 px) on both sides, so the whole button is 32 px.
DERIVED = {
    "button_inner": TARGET - 2 * 5 - 2 * BORDER,   # 20
    "glyph_inner": TARGET - 2 * 3 - 2 * BORDER,    # 24
    "glyph_wide": TARGET - 2 * 6 - 2 * BORDER,     # 18
    "header_inner": HEADER - 2 * 6,                # 32: the header less its padding.
    "risk_gap": 3 * SPACE,                         # 48: what cannot be undone stands this far apart.
    "overview_head": VSPACE + 4 + BORDER,          # 17: level with the name in the button beside it.
    "search_field": ROW + 20,                      # 56: Sök's own field, a little higher than a row.
    "fade": ROW // 2,                              # 18: the fade at a scrolling side panel's edge.
}
SEARCH_FIELD = DERIVED["search_field"]

# The folder symbol is drawn on a 48 px square with the folder 34 px wide, so it is rendered a
# little larger than 40 px for the folder itself to be 40 px (icons.svg).
SYMBOL = round(FOLDER * 48 / 34)
# KLART's thin glyphs fill about 19 of their 24 px: rendered at this size they are ICON px tall.
GLYPH = round(ICON * 24 / 19)


# A maximised window on a big screen (a 32" screen is 2560 or more across): not stretched from edge
# to edge with nothing in the middle, but a sheet in the middle, almost as high as the screen, with
# the rest of the screen veiled (widgets.Sheet). A laptop's screen is filled as always.
BIG = 1800      # A screen at least this wide, in logical pixels, gets the sheet.
WIDE = 1440     # Utforskaren and Terminal: files in many columns, long lines.
READ = 1080     # Anteckningar, AI and Flow: text and few controls.
COLUMN = 880    # Rows with a name to the left and a control to the right, however wide their page is.
ROOMY = 1.15    # The text on the sheet: a step larger, for a screen that stands further away.
SIDEBAR_ROOMY = round(SIDEBAR * ROOMY)  # 212: the side panel's words need the same step.


def sidebar(roomy=False, wide=False):
    """The side panel's width. wide: a theme whose typeface has letters of one width (C64, Amiga)
    needs a step more for the same words."""
    return round((SIDEBAR_ROOMY if roomy else SIDEBAR) * (1.12 if wide else 1))
PROGRAM = 132   # A program in Alla program, at the least: its name and what it is, in columns.
SEARCH = 640    # Sök: room for a file's name and the folder it lives in.
ASK = 1.3       # Times as wide when it shows what a sentence will come to (askview.py).
HITS = 8        # The rows it shows at once. The arrows reach the rest.
GROUP = 108     # The category's name to the left of its programs, "Film och musik" at the longest.
CELL = 96       # A file or folder in the grid, with room for its name; CELL_ROOMY on a sheet.
CELL_ROOMY = round(CELL * ROOMY)


def programs(width, large=False):
    """Alla program on a page this wide: (how many programs beside each other, whether the category
    stands to the left of them). In a narrow window it stands above. large: the page is on a sheet."""
    step = ROOMY if large else 1
    room = width - 2 * CONTENT
    beside = room >= (GROUP + 2 * PROGRAM) * step
    if beside:
        room -= GROUP * step
    return max(1, int(room // (PROGRAM * step))), beside


def sheet(width, height, widest):
    """(x, y, width, height) of a maximised window's sheet on a surface of this size."""
    wide = min(widest, width - 2 * CONTENT)
    return (width - wide) // 2, CONTENT, wide, height - 2 * CONTENT


def roomy(text):
    """The finished stylesheet's text sizes again, a step larger, for windows shown as a sheet."""
    rules = []
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        size = re.search(r"font-size: (\d+)px", body)
        if size:
            names = ", ".join("window.roomy " + name.strip() for name in selectors.split(","))
            rules.append(f"{names} {{ font-size: {round(int(size[1]) * ROOMY)}px; }}\n")
    # A tab is made for thirteen letters (Kortkommandon): it takes the same step.
    return "".join(rules) + f"window.roomy notebook > header > tabs > tab {{ min-width: {round(145 * ROOMY)}px; }}\n"


def css(text):
    """klart.css with every $name replaced by its value in px, longest names first so $header_inner
    is not read as $header followed by _inner."""
    values = {**TOKENS, **DERIVED, **{"text_" + name: size for name, size in TYPE.items()}}
    for name in sorted(values, key=len, reverse=True):
        text = text.replace("$" + name, f"{values[name]}px")
    return text
