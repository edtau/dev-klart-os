"""KLART LUFT 2.0: the shared measures of every KLART window, in one place.

Logical pixels at 100 % scaling. GTK multiplies them by the display's scale, and text follows the
font scaling, so nothing here works against the accessibility settings. klart.css writes them as
$name (design.css replaces them before GTK reads the file), and Python code takes them from here:
no window, panel or picture repeats a number of its own.
"""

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
}

# The folder symbol is drawn on a 48 px square with the folder 34 px wide, so it is rendered a
# little larger than 40 px for the folder itself to be 40 px (icons.svg).
SYMBOL = round(FOLDER * 48 / 34)
# KLART's thin glyphs fill about 19 of their 24 px: rendered at this size they are ICON px tall.
GLYPH = round(ICON * 24 / 19)


def css(text):
    """klart.css with every $name replaced by its value in px, longest names first so $header_inner
    is not read as $header followed by _inner."""
    values = {**TOKENS, **DERIVED}
    for name in sorted(values, key=len, reverse=True):
        text = text.replace("$" + name, f"{values[name]}px")
    return text
