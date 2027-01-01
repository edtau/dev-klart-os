"""KLART's colours and type in one place. No GTK, so every part can share it and tests can compare.

The workspace, the GTK theme for programs, Labwc's title bars, search, the lock screen and
the terminal all take their colours from here, so the desktop looks like one thing.
"""
from design import DERIVED, TYPE as TEXT  # The five text sizes, shared with klart.css (design.TYPE).

# warn and danger are for warnings that must be read and for buttons that erase.
NAMES = ("paper", "ink", "line", "muted", "panel", "tabs", "sel", "accent", "dim", "mark", "warn", "danger")
# accent (light): one muted, cool lake blue (KLART LUFT, next level: #5a7a8a, a shade deeper so text
# in it keeps WCAG AA on frosted glass over any backdrop). Dark is made to rest the eyes (Eddie's
# choice in January 2027, docs/DESIGN.md): text in a warm, light grey that does not glare (11.8:1),
# the header and the side panel as one dark surface with the page a step lighter, and every surface
# in the same blue-grey, so they differ in lightness alone.
LIGHT = dict(zip(NAMES, ("#ffffff", "#202a30", "#dce1e3", "#52616b", "#f6f8f8",
                         "#edf0f1", "#dfeaed", "#4e6b7a", "#56656d", "#376472", "#cb7960", "#b0503a")))
DARK = dict(zip(NAMES, ("#181c1e", "#d5d6d2", "#2b3032", "#9ca5a6", "#121516",
                        "#131719", "#232c2f", "#95c8d1", "#929a9c", "#73b0bc", "#d7a677", "#ce816e")))
# Frosted glass: how opaque each layer is. Wayfire blurs only what lies behind the window's own
# area. Text sits on at least the window layer, which is opaque enough for WCAG AA (4.5:1) even
# over a black or white backdrop; tests/test_palette.py checks it.
# Förfining 3: very little see-through. The blur behind is felt more than seen, as in a pane of
# frosted glass; the side panel is as near opaque as the window, so the panel and the page read as
# two tones of one material rather than a hole beside a sheet.
GLASS = {False: {"window": 0.94, "panel": 0.86, "reading": 0.985, "control": 0.95, "title": 0.92},
         True: {"window": 0.92, "panel": 0.84, "reading": 0.98, "control": 0.95, "title": 0.92}}
# The terminal's background when it is see-through (Inställningar → Genomskinlig terminal): only
# just, so the picture behind is a hint and the text stays as clear as on paper.
TERMINAL_SEE_THROUGH = {False: 0.93, True: 0.88}
NAV = "#304e58"  # Title bars and the sidebar marker, the same in light and dark.
FRAME = "#87959c"  # Window and menu borders against white.
# Skärmklipp: the veil over what is not chosen, and the edge of what is, on a picture of any colours.
CLIP_VEIL = (0, 0, 0, 0.45)
CLIP_EDGE = (1, 1, 1, 0.9)
FLAT = "#29485b"  # The plain background when no picture is wanted.
SANS, MONO = "Inter", "JetBrains Mono"

# The terminal at night (and foot): a quiet palette built from the same blue-green.
TERMINAL = {
    "background": "181c1e", "foreground": "d5d6d2",
    "regular0": "262d30", "regular1": "d08f7c", "regular2": "a3bf97", "regular3": "d9c08c",
    "regular4": "8fb0cc", "regular5": "b79ab4", "regular6": "8cc0c8", "regular7": "c9ccc9",
    "bright0": "8a9396", "bright1": "dea593", "bright2": "b7cfac", "bright3": "e6d2a8",
    "bright4": "a7c3da", "bright5": "c9b0c6", "bright6": "a6d1d8", "bright7": "e4e5e1",
    "selection-background": "2e3c3f", "selection-foreground": "d5d6d2",
}


# KLART Terminal in daylight: ink on paper, the same hues darkened until every colour reads
# against white (WCAG AA, 4.5:1), so ls, git and compilers stay legible.
TERMINAL_LIGHT = {
    "background": "ffffff", "foreground": "202a30",
    "regular0": "2a3439", "regular1": "a5442c", "regular2": "4a7336", "regular3": "7f6212",
    "regular4": "2f5f8a", "regular5": "7d4f78", "regular6": "2b6b76", "regular7": "52616b",
    "bright0": "52616b", "bright1": "93391f", "bright2": "3c6129", "bright3": "6c520a",
    "bright4": "234f78", "bright5": "6a4065", "bright6": "205a64", "bright7": "202a30",
    "selection-background": "dfeaed", "selection-foreground": "202a30",
}


def terminal(dark):
    """The terminal's colours, light or dark with the desktop: 16 ANSI colours, text, background,
    selection and a cursor in KLART's mark."""
    values = dict(TERMINAL if dark else TERMINAL_LIGHT)
    values["cursor"] = colors(dark)["mark"].lstrip("#")
    return values


def colors(dark):
    return DARK if dark else LIGHT


# Colour themes: the same twelve names as LIGHT and DARK, so every part of KLART follows. Each
# keeps WCAG AA for text on its surfaces (tests/test_palette.py). A theme without "dark" looks
# the same day and night. ansi: the terminal's 16 colours, regular 0-7 then bright 0-7.
# mood: what the theme is for, shown under its name in Inställningar. They follow what research
# on colour and feeling supports (docs/FARGTEMAN.md): brightness and saturation matter far more
# than hue; saturated and bright colours raise arousal, red most, blue and green least; brighter
# feels more pleasant; high contrast and vivid colour tire some people; and in the evening the
# screen's blue and brightness keep you awake. Red does not help focus: that effect has not held up.
THEMES = {
    # Commodore 64: the blue screen inside the light blue border, yellow and cyan as on the C64
    # (colodore's palette), the text made lighter than the C64's so it can be read for hours.
    "c64": {"name": "C64", "sans": MONO, "dark_only": True, "nav": "#5d5ad9", "frame": "#706deb", "flat": "#706deb",
            "light": ("#2e2c9b", "#d4d2ff", "#4a48b8", "#bfbdf9", "#28268c", "#23217d", "#4240b0",
                      "#edf171", "#b8b6f5", "#75cec8", "#c67075", "#e8999d"),
            "ansi": ("000000", "e8999d", "a9ff9f", "edf171", "b8b6ff", "d79ad8", "75cec8", "d4d2ff",
                     "4a4a4a", "f0b3b6", "c6ffbf", "f5f7a8", "d4d2ff", "e8bde9", "a6e6e1", "ffffff")},
    # Amiga Workbench 1.3: blue, white and orange.
    "amiga": {"name": "Amiga", "sans": MONO, "dark_only": True, "nav": "#003a75", "frame": "#ffffff", "flat": "#0055aa",
              "light": ("#0055aa", "#ffffff", "#3a7cc0", "#d3e3f4", "#004a94", "#003f80", "#003266",
                        "#ffc285", "#bed3ea", "#ff8800", "#ff8800", "#ffc0b8"),
              "ansi": ("000022", "ff9d8f", "a8e6a0", "ffc285", "bcd6f5", "f0b0e0", "a8e0f0", "ffffff",
                       "4a6a90", "ffbfb5", "c6f2c0", "ffd9b0", "d8e8fa", "f7cdee", "c8eef8", "ffffff")},
    # Ögonvila: warm paper and ink, no pure white or black and little blue light, a little less
    # contrast than KLART's own but well above AA.
    "ogonvila": {"name": "Ögonvila", "mood": "Trötta ögon", "nav": "#6b5638", "frame": "#b3a58a", "flat": "#8c7a5c",
                 "light": ("#f5efe1", "#3a332b", "#e3d9c4", "#6b604f", "#efe7d4", "#e9dfc9", "#e7ddc3",
                           "#795c2e", "#675d4c", "#8a6a3a", "#b2763b", "#a44e39"),
                 "dark": ("#26221d", "#e8dfcd", "#3e372e", "#b8ab94", "#2c2721", "#221e19", "#45392a",
                          "#e0b878", "#a99d88", "#d4a35a", "#d9a066", "#c57c68")},
    # Fokus: grey on grey and one colour, for what needs attention; nothing else draws the eye.
    "fokus": {"name": "Fokus", "mood": "När tankarna far iväg", "nav": "#222222", "frame": "#9a9a9a", "flat": "#3a3a3a",
              "light": ("#fbfbfb", "#111111", "#e6e6e6", "#555555", "#f4f4f4", "#eeeeee", "#e9e9e9",
                        "#af4801", "#5e5e5e", "#b44a00", "#c26a00", "#a32a12"),
              "dark": ("#141414", "#eeeeee", "#2c2c2c", "#a8a8a8", "#1b1b1b", "#101010", "#333333",
                       "#ffa64d", "#9a9a9a", "#ffa64d", "#e0943a", "#d36148")},
    # Lugn: soft sage and mist, low saturation, and no alarm red: warnings in soft amber.
    "lugn": {"name": "Lugn", "mood": "Mot stress och oro", "nav": "#3f5a4e", "frame": "#a3b5a8", "flat": "#6f8f80",
             "light": ("#f6f8f4", "#2b3a33", "#dde5dc", "#56665d", "#eef3ec", "#e7eee5", "#dce9de",
                       "#486e5b", "#5b6b62", "#6f8f9c", "#af823e", "#9a5d50"),
             "dark": ("#1d2420", "#e1e9e3", "#33403a", "#aebbb3", "#222b26", "#19201c", "#34483e",
                      "#9fcfb3", "#9fada5", "#a6bfd0", "#d6b27a", "#c88a7c")},
    # Dämpat: for when everything is too much. Warm grey with almost no colour and about half
    # KLART's contrast (still above AA): vivid colour and hard contrast are what tire the eyes
    # (Wilkins), saturation raises arousal, and red, the colour of anger, is left out.
    "dampat": {"name": "Dämpat", "mood": "När det blir för mycket", "nav": "#4a4844", "frame": "#a8a49c",
               "flat": "#7a7770",
               "light": ("#e9e7e2", "#44423d", "#d6d3cc", "#5c5952", "#e3e0da", "#dddad3", "#d5d1c8",
                         "#4c5a54", "#5f5c55", "#6f7f77", "#8a6a3a", "#85584a"),
               "dark": ("#2a2927", "#c9c5bd", "#3c3a37", "#aba79f", "#302f2c", "#252422", "#3f3c38",
                        "#9fb2a9", "#9b978f", "#8fa39a", "#c9a46a", "#c08b78")},
    # Ljusning: for grey, heavy days. Bright and clear, with sky blue and fresh green, the hues
    # people find most pleasant (Valdez & Mehrabian); brightness itself reads as good.
    "ljusning": {"name": "Ljusning", "mood": "För grå, tunga dagar", "nav": "#1f6f9a", "frame": "#a9d2e6",
                 "flat": "#5aa6c9",
                 "light": ("#fffdf8", "#1f2a36", "#dce6ee", "#4b5a69", "#f3f8fb", "#eaf3f8", "#d9edf2",
                           "#1f6f9a", "#56636f", "#2f9a6a", "#b26a00", "#b0413e"),
                 "dark": ("#17222c", "#e8f0f5", "#2b3a47", "#a9bac7", "#1c2934", "#141d26", "#28465a",
                          "#7cc4e8", "#9db0be", "#6fd3a0", "#f0b860", "#f08a80")},
    # Pigg: tired in the middle of the day. Cool white and a clear blue, crisp contrast: bright,
    # blue-rich light is what makes people more alert. For the day, not the evening.
    "pigg": {"name": "Pigg", "mood": "Trött mitt på dagen", "nav": "#0b4fb0", "frame": "#8fb4e6", "flat": "#2a6fd0",
             "light": ("#f7fbff", "#0b1420", "#d3e0ee", "#3e5068", "#eaf2fb", "#e0ecf8", "#d4e4f5",
                       "#0b5fd0", "#4a5b70", "#0b84e0", "#a85d00", "#c0262d"),
             "dark": ("#0d1522", "#f2f7ff", "#243249", "#a8b8d0", "#121c2c", "#0a111c", "#1d3a66",
                      "#6fb0ff", "#9aabc4", "#49a8ff", "#f5b04a", "#ff7b80")},
    # Kvällsvila: before sleep. Always dark, dim amber text and almost no blue: in the evening a
    # screen's blue and brightness hold back melatonin. Dimmer screen and Läsläge help more.
    "kvallsvila": {"name": "Kvällsvila", "mood": "Inför sömnen", "dark_only": True, "nav": "#3a2a18",
                   "frame": "#5a4630", "flat": "#2a2016",
                   "light": ("#1f1912", "#d2b07c", "#3a2f22", "#ad9573", "#261f17", "#1a140e", "#3b2e1e",
                             "#dca456", "#a58e6c", "#d08f3c", "#d49a4c", "#cf7b5a"),
                   "ansi": ("1f1912", "d98a6a", "b5b46a", "dcb256", "c49a6c", "c98f7a", "a8a878", "d2b07c",
                            "6a5a44", "e6a184", "cccb86", "ecc878", "d8b48a", "deab98", "c2c298", "eedcbc")},
    # Grafit: modern and neutral: cool graphite grey and one indigo, crisp but never pure black on white.
    # After Radix Colors' slate and indigo scales (WorkOS, MIT), made to KLART's twelve roles.
    "grafit": {"name": "Grafit", "nav": "#2b3350", "frame": "#b9bbc6", "flat": "#3b4256",
               "light": ("#fcfcfd", "#272b31", "#e0e1e6", "#5d6169", "#f6f6f8", "#efeff2", "#e1e9ff",
                         "#3a5bc7", "#60646c", "#3e63dd", "#ab6400", "#ce2c31"),
               "dark": ("#18191b", "#e4e6ea", "#2e3135", "#b0b4ba", "#1e1f22", "#131416", "#1d2e62",
                        "#9eb1ff", "#9a9ea6", "#7b93f4", "#ffc53d", "#ec5d5e")},
    # Pastell: soft pastels on lavender grey: gentle contrast in daylight, a warm dark mauve at night.
    # After Catppuccin Latte and Mocha (MIT), with text darkened in daylight for WCAG AA everywhere.
    "pastell": {"name": "Pastell", "nav": "#6c3fc4", "frame": "#bcc0cc", "flat": "#8c8fa1",
               "light": ("#eff1f5", "#3e4159", "#ccd0da", "#55586f", "#e6e9ef", "#dce0e8", "#d5d6f2",
                         "#7232cc", "#585b72", "#8839ef", "#c35a12", "#c20e35"),
               "dark": ("#1e1e2e", "#cdd6f4", "#313244", "#bac2de", "#242436", "#181825", "#3d3b5e",
                        "#cba6f7", "#a6adc8", "#cba6f7", "#fab387", "#f38ba8")},
    # Skymning: dusk: warm rose paper and pine blue by day, a muted violet evening at night.
    # After Rosé Pine Dawn and Moon (MIT), with text darkened in daylight for WCAG AA everywhere.
    "skymning": {"name": "Skymning", "nav": "#286983", "frame": "#cecacd", "flat": "#8f7fa6",
               "light": ("#faf4ed", "#4a4570", "#dfdad9", "#5f5a7d", "#f4ece5", "#ede3da", "#eadbd8",
                         "#286983", "#625d7f", "#b4637a", "#b97a1d", "#a24d65"),
               "dark": ("#232136", "#e0def4", "#393552", "#a8a4c2", "#2a273f", "#1d1b2d", "#3c3952",
                        "#c4a7e7", "#9995b4", "#ea9a97", "#f6c177", "#eb6f92")},
    # Skog: forest: cream paper with moss and fir green, a soft grey-green night, low saturation.
    # After Everforest (MIT), with ink and accents deepened so text keeps WCAG AA.
    "skog": {"name": "Skog", "nav": "#3b5a45", "frame": "#bdc3af", "flat": "#6f8270",
               "light": ("#fdf6e3", "#3f4a50", "#e0dcc7", "#56636a", "#f4f0d9", "#ece8d0", "#e2e6c8",
                         "#2a7055", "#5a666c", "#6f8c00", "#b1810b", "#c03a38"),
               "dark": ("#2d353b", "#d8cdb2", "#475258", "#afb7ab", "#343f44", "#262d32", "#3b4947",
                        "#a7c080", "#a0aba3", "#83c092", "#dbbc7f", "#e99092")},
    # Nordljus: something new, a winter night with aurora green and violet.
    "nordljus": {"name": "Nordljus", "nav": "#2a2160", "frame": "#3a4470", "flat": "#1b2550",
                 "light": ("#f5f7ff", "#1b2240", "#dfe4f5", "#4c5677", "#eef1fb", "#e6eaf7", "#dfe6fb",
                           "#1b6e53", "#59627f", "#6b4fd6", "#b7791f", "#b4364a"),
                 "dark": ("#121829", "#e6ebff", "#273152", "#a9b3d6", "#161d33", "#0f1424", "#243058",
                          "#6ee7b7", "#97a2c8", "#b79cff", "#f2c46d", "#ff7a8a")},
}
# The themes made for a feeling, in the order Förslag efter hur du mår offers them; then the looks,
# with KLART's own ("") first.
MOODS = ("lugn", "dampat", "ljusning", "pigg", "fokus", "ogonvila", "kvallsvila")
LOOKS = ("", "grafit", "pastell", "skymning", "skog", "nordljus", "c64", "amiga")
# Inställningar → Färgtema lists every palette once, in one list and this order: KLART's own and
# the modern looks, the themes made for a feeling, then retro. Förslag efter hur du mår picks one
# of the same palettes, openly in that list; nothing chooses a palette or a mode behind the scenes.
PALETTES = ("", "grafit", "pastell", "skymning", "skog", "nordljus", *MOODS, "c64", "amiga")
_STANDARD = {}
THEME = ""  # The theme in use, a key in THEMES, or "" for KLART's own.


# KLART's own dark (DARK), after klart.css: the same rows and the same air, but fewer things that shine.
EVENING_CSS = """
/* The accent shows where you are and what can be done, never a heading: those are quiet words. */
.section, .overview label.section, list.programs label.section { color: @muted; font-weight: 500; }
/* Light letters on dark look bolder than dark ones on light: a step lighter reads the same. */
.title { font-weight: 600; }
.side button.current label, .side list row:selected label, button.theme-row.current label { font-weight: 500; }
/* The header and the side panel are one dark surface here, so what stands out from them is the page's. */
headerbar.combined .tab.front, .switcher .blank { background: @paper; }
treeview:hover { background-color: alpha(@ink, 0.04); }
/* Files picked among others: no accent line beside them, so a clearer tone (picked below). */
iconview.files:selected, treeview:selected { background-color: mix(@sel, @accent, 0.10); }
/* A dark window on a dark picture: a faint light edge, where a shadow alone would be lost. */
dialog.csd > decoration, window.csd > decoration {
  box-shadow: 0 0 0 1px alpha(@ink, 0.09), 0 14px 40px alpha(black, 0.42), 0 2px 6px alpha(black, 0.2); }
"""


def evening_css(dark):
    """EVENING_CSS when KLART's own dark is in use; the other themes keep their own look."""
    return EVENING_CSS if dark and not THEME else ""


def picked(c, dark):
    """What is picked among others: files, and text marked in the terminal, in code and in other programs.
    The row you stand on has the accent line too. This has only its tone, and KLART's own dark keeps @sel
    quiet, so there it is a step clearer (1.5:1 against the page, and quieter text on it keeps AA)."""
    return mix(c["sel"], c["accent"], .10) if dark and not THEME else c["sel"]


def dark_only(key=None):
    """C64, Amiga and Kvällsvila have no light version: the desktop treats them as dark day and
    night, so every part that differs between light and dark (folder cards, symbols) takes its
    dark side. key: that theme instead of the one in use."""
    return bool(THEMES.get(THEME if key is None else key, {}).get("dark_only"))


def use(name):
    """Choose a colour theme by its key in THEMES; anything else is KLART's own. Every colour in
    this module follows, so the windows, search, title bars and terminal change together."""
    g = globals()
    if not _STANDARD:
        _STANDARD.update(LIGHT=LIGHT, DARK=DARK, NAV=NAV, FRAME=FRAME, FLAT=FLAT, SANS=SANS,
                         TERMINAL=TERMINAL, TERMINAL_LIGHT=TERMINAL_LIGHT)
    g.update(_STANDARD)
    theme = THEMES.get(name)
    g["THEME"] = name if theme else ""
    if theme is None:
        return False
    light = dict(zip(NAMES, theme["light"]))
    dark = dict(zip(NAMES, theme.get("dark", theme["light"])))
    g.update(LIGHT=light, DARK=dark, NAV=theme["nav"], FRAME=theme["frame"], FLAT=theme["flat"],
             SANS=theme.get("sans", _STANDARD["SANS"]))
    for key, c, base in (("TERMINAL", dark, _STANDARD["TERMINAL"]),
                         ("TERMINAL_LIGHT", light, _STANDARD["TERMINAL_LIGHT"])):
        values = dict(base)
        if "ansi" in theme:
            values.update(zip([f"regular{i}" for i in range(8)] + [f"bright{i}" for i in range(8)], theme["ansi"]))
        values.update({"background": c["paper"][1:], "foreground": c["ink"][1:],
                       "selection-background": c["sel"][1:], "selection-foreground": c["ink"][1:]})
        # Every colour a program writes in can be read on this theme's paper, the grey too: many
        # write their quieter lines in it. Black stays black: it is what lies behind a colour.
        for name in [f"{kind}{n}" for kind in ("regular", "bright") for n in range(8)]:
            if name != "regular0" or luminance(c["paper"]) > .3:
                values[name] = readable("#" + values[name], c["paper"])[1:]
        g[key] = values
    return True


# KLART LUFT: the wallpaper's light colours the surfaces a little, like frosted glass would,
# without real blur (Labwc has none, and it costs on old graphics). Text, accent and warnings
# keep their colours, so contrast never changes. How much of the wallpaper each surface takes:
TINT = {"paper": .04, "panel": .10, "tabs": .12, "line": .10, "sel": .10}


def _rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def mix(base, other, amount):
    """base with amount (0–1) of other, as #rrggbb."""
    a, b = _rgb(base), _rgb(other)
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def luminance(color):
    """WCAG relative luminance of #rrggbb."""
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(v) for v in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """WCAG contrast ratio of two colours, 1 to 21."""
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def readable(colour, *surfaces, need=4.5):
    """The colour as it is where it keeps need:1 on every surface; else as little lighter or darker
    as that takes, in the same hue."""
    end = "#000000" if luminance(surfaces[0]) > .3 else "#ffffff"
    for step in range(101):
        found = mix(colour, end, step / 100)
        if min(contrast(found, surface) for surface in surfaces) >= need:
            return found
    return end


# The darkest and the lightest a backdrop can be: what the contrast guard assumes when it does not
# know the picture behind (search, the game library, a wallpaper that cannot be read).
EXTREMES = ("#000000", "#ffffff")


def guarded_alpha(colours, surface, alpha, backdrops=EXTREMES, need=4.5):
    """The contrast guard for see-through surfaces: the least opacity, from alpha up, at which
    every colour keeps need:1 on surface laid over each backdrop, or as much as it has on the
    surface itself where that is less (the guard cannot add contrast a colour never had). A
    light, busy wallpaper behind dark glass costs see-through, never legibility."""
    def enough(a):
        for backdrop in backdrops:
            seen = mix(backdrop, surface, a)
            for colour in colours:
                if contrast(colour, seen) < min(need, contrast(colour, surface)) - 1e-6:
                    return False
        return True
    if enough(alpha):
        return alpha
    for step in range(int(alpha * 100) + 1, 101):
        if enough(step / 100):
            return step / 100
    return 1.0


def glass_layers(dark, backdrops=EXTREMES):
    """GLASS for light or dark, each layer made more opaque where the theme's text would read
    worse than WCAG AA over these backdrops (the window and panel layers carry text; the reading
    layer carries the most)."""
    c, layers = colors(dark), dict(GLASS[dark])
    text = [c[name] for name in ("ink", "muted", "dim", "accent")]
    for layer, surface in (("window", "paper"), ("panel", "panel"), ("reading", "paper"),
                           ("control", "paper"), ("title", "tabs")):
        layers[layer] = guarded_alpha(text, c[surface], layers[layer], backdrops)
    return layers


def terminal_alpha(dark, alpha, backdrops=EXTREMES):
    """The see-through terminal's opacity: its text and its 16 colours (but the two greys that are
    the background's own) keep WCAG AA over what lies behind, or what they have when opaque."""
    t = terminal(dark)
    names = ["foreground"] + [f"{kind}{n}" for kind in ("regular", "bright") for n in range(1, 8)]
    return guarded_alpha(["#" + t[name] for name in names], "#" + t["background"], alpha, backdrops)


def extremes(pixels, channels):
    """The darkest and the lightest colour of a small picture of the wallpaper (raw RGB(A) bytes),
    one in fifty pixels in from each end, so a single bright speck does not count."""
    found = sorted(("#" + "".join(f"{v:02x}" for v in pixels[i:i + 3]) for i in range(0, len(pixels) - 2, channels)),
                   key=luminance)
    if not found:
        return EXTREMES
    edge = len(found) // 50
    return found[edge], found[-1 - edge]


def calm(tint, dark):
    """The wallpaper's average colour, softened: less saturated, and at the surface's lightness,
    so a red sunset gives a warm hint and never a red window. Dark surfaces take a little less:
    the darker a surface is, the more the same colour shows in it."""
    r, g, b = _rgb(tint)
    grey = (r + g + b) / 3
    soft = [grey + (c - grey) * (.25 if dark else .3) for c in (r, g, b)]
    target = 40 if dark else 225
    shift = target - sum(soft) / 3
    return "#" + "".join(f"{max(0, min(255, round(c + shift))):02x}" for c in soft)


def tinted(dark, tint=None):
    """The palette for light or dark, coloured a little by the wallpaper's average colour."""
    base = colors(dark)
    if not tint:
        return base
    soft = calm(tint, dark)
    return {name: mix(value, soft, TINT[name]) if name in TINT else value for name, value in base.items()}


def average(pixels, channels):
    """Average #rrggbb of raw RGB(A) bytes, for a small picture of the wallpaper."""
    count = len(pixels) // channels or 1
    sums = [sum(pixels[i::channels]) for i in range(3)]
    return "#" + "".join(f"{round(total / count):02x}" for total in sums)


def hex8(color, alpha="ff"):
    """#rrggbb as rrggbbaa, the form fuzzel wants."""
    return color.lstrip("#") + alpha


def fuzzel_args(dark, prompt, placeholder="", tint=None, glass=False):
    """Search and menus (KLART LUFT): the workspace's colours, tinted by the wallpaper like the
    windows, a surface that lets a little of the desktop through, small corners, airy rows, no
    icons. The text stays fully opaque."""
    c = tinted(dark, tint)
    args = [
        "--font", f"{SANS}:size=12.5",
        "--line-height", "32",
        "--prompt", prompt,
        # Frosted where Wayfire blurs behind it; nearly opaque where nothing does.
        "--background-color", hex8(c["paper"], "e0" if glass else "f0"),
        "--text-color", hex8(c["ink"]),
        "--prompt-color", hex8(c["muted"]),
        "--input-color", hex8(c["ink"]),
        "--match-color", hex8(strong(c)),
        "--selection-color", hex8(c["sel"]),
        "--selection-text-color", hex8(c["ink"]),
        "--selection-match-color", hex8(c["accent"]),
        "--border-color", hex8(c["line"]),
        "--border-width", "0",
        "--border-radius", "0",
        "--width", "46",
        "--lines", "10",
        "--horizontal-pad", "28",
        "--vertical-pad", "22",
        "--inner-pad", "14",
        "--no-icons",
    ]
    if placeholder:
        args += ["--placeholder", placeholder, "--placeholder-color", hex8(c["dim"])]
    return args


def console_issue():
    """The login on screen 1 (agetty's issue file): the console in KLART's dark colours and
    KLART's name above the prompt, nothing else. \\e is agetty's escape; ]P sets one of the
    console's sixteen colours (0 the background, 7 the text, 15 bold text), then the screen is
    cleared so the new background fills it. Words are left out: the prompt is the system's own,
    in its language."""
    c = DARK
    colours = {"0": c["paper"], "7": c["ink"], "8": c["dim"], "f": c["ink"], "4": c["mark"], "c": c["mark"]}
    palette_codes = "".join(f"\\e]P{index}{value.lstrip('#')}" for index, value in colours.items())
    return palette_codes + "\\e[2J\\e[H\n\n\n    \\e{bold}KLART OS\\e{reset}\n\n"


def swaylock_args():
    """The lock screen: the dark palette, a thin ring in the accent colour, no clutter."""
    c = DARK
    plain = lambda key: c[key].lstrip("#")  # noqa: E731
    return ["-c", plain("paper"), "--font", SANS,
            "--inside-color", plain("paper"), "--inside-clear-color", plain("paper"),
            "--inside-ver-color", plain("paper"), "--inside-wrong-color", plain("paper"),
            "--ring-color", plain("line"), "--ring-ver-color", plain("mark"),
            "--ring-wrong-color", "d08770", "--ring-clear-color", plain("line"),
            "--key-hl-color", plain("mark"), "--bs-hl-color", plain("muted"),
            "--line-color", "00000000", "--line-clear-color", "00000000",
            "--line-ver-color", "00000000", "--line-wrong-color", "00000000",
            "--separator-color", "00000000",
            "--text-color", plain("ink"), "--text-ver-color", plain("ink"),
            "--text-wrong-color", plain("ink"), "--text-clear-color", plain("ink")]


# Code in Geany: few colours, low contrast between them, high contrast against the page.
CODE_LIGHT = {"comment": "#7a878e", "keyword": "#274e5b", "string": "#4f7a3a", "number": "#9a5b2e",
              "type": "#6b4f86", "function": "#2f5f8a", "preprocessor": "#8a5a2b", "error": "#b0503a"}
CODE_DARK = {"comment": "#858f92", "keyword": "#8cc0c8", "string": "#a3bf97", "number": "#d7a677",
             "type": "#b79ab4", "function": "#8fb0cc", "preprocessor": "#d9c08c", "error": "#d08f7c"}
GEANY = {False: "klart.conf", True: "klart-mork.conf"}
# Where a theme brings its own sixteen colours (C64, Amiga, Kvällsvila), code is written in them.
_CODE_ANSI = {"keyword": "bright6", "string": "regular2", "number": "regular3", "type": "regular5",
              "function": "regular4", "preprocessor": "bright3", "error": "regular1"}


def code(dark):
    """The colours of code in the theme in use, each one readable on the page and on the line the
    cursor is on. Comments are quieter than the rest, never too faint to read."""
    c, found = colors(dark), dict(CODE_DARK if dark else CODE_LIGHT)
    if "ansi" in THEMES.get(THEME, {}):
        own = terminal(dark)
        found.update({name: "#" + own[key] for name, key in _CODE_ANSI.items()}, comment=c["dim"])
    return {name: readable(value, c["paper"], c["panel"]) for name, value in found.items()}


def geany_scheme(dark):
    """A Geany colour scheme (~/.config/geany/colorschemes format) from the palette."""
    c, k = colors(dark), code(dark)
    bg = c["paper"]

    def style(fg, bold=False, italic=False, back=bg):
        return f"{fg};{back};{str(bold).lower()};{str(italic).lower()}"
    styles = {
        "default": style(c["ink"]),
        "error": style(k["error"], bold=True),
        "selection": f"{c['ink']};{picked(c, dark)};false;true",
        "current_line": f"{c['ink']};{c['panel']};true",
        "brace_good": style(c["mark"], bold=True),
        "brace_bad": style(k["error"], bold=True),
        "margin_line_number": style(c["dim"], back=c["panel"]),
        "margin_folding": style(c["dim"], back=c["panel"]),
        "fold_symbol_highlight": c["paper"],
        "indent_guide": style(c["line"]),
        "caret": f"{c['ink']};{c['ink']};false",
        "marker_line": f"{c['ink']};{c['sel']}",
        "marker_search": f"{c['ink']};{c['sel']}",
        "marker_mark": f"{c['ink']};{c['tabs']}",
        "call_tips": f"{c['ink']};{c['panel']};false;false",
        "white_space": style(c["line"]),
        "comment": style(k["comment"], italic=True),
        "comment_doc": "comment", "comment_line": "comment", "comment_line_doc": "comment",
        "comment_doc_keyword": style(k["comment"], bold=True, italic=True),
        "comment_doc_keyword_error": style(k["error"], italic=True),
        "number": style(k["number"]), "number_1": "number", "number_2": "number",
        "type": style(k["type"]), "class": "type",
        "function": style(k["function"]), "parameter": "default",
        "keyword": style(k["keyword"], bold=True), "keyword_1": "keyword", "keyword_2": style(k["type"]),
        "keyword_3": "keyword", "keyword_4": "keyword",
        "identifier": "default", "identifier_1": "default", "identifier_2": "default",
        "identifier_3": "default", "identifier_4": "default",
        "string": style(k["string"]), "string_1": "string", "string_2": "string", "string_3": "string",
        "string_4": "string", "string_eol": style(k["error"]), "character": "string",
        "backticks": "string", "here_doc": "string",
        "label": style(k["preprocessor"], bold=True), "preprocessor": style(k["preprocessor"]),
        "regex": style(k["number"]), "operator": style(c["muted"]), "decorator": style(k["preprocessor"]),
        "other": style(c["muted"]),
        "tag": "keyword", "tag_unknown": "error", "tag_end": "keyword", "attribute": "type",
        "attribute_unknown": "error", "value": "string", "entity": "number",
        "line_added": style(k["string"]), "line_removed": style(k["error"]), "line_changed": style(k["preprocessor"]),
    }
    name = "KLART mörk" if dark else "KLART ljus"
    lines = ["[theme_info]", f"name={name}", "description=KLART OS, samma färger som skrivbordet",
             "version=1.0", "author=KLART OS", "url=", "compat=1.22;1.23;1.23.1;1.24;1.25;1.26;1.27;1.28;"
             "1.29;1.30;1.31;1.32;1.33;1.34;1.35;1.36;1.37;1.38;2.0", "", "[named_styles]"]
    lines += [f"{key}={value}" for key, value in styles.items()]
    return "\n".join(lines) + "\n"


GTK4_MARK = "/* KLART: generated from desktop/palette.py. Remove this line to keep your own changes. */"


def strong(c):
    """The mark where text can be read in it and on it, else the accent, which always can."""
    return c["mark"] if contrast(c["mark"], c["paper"]) >= 4.5 else c["accent"]


def _gtk4_names(c, dark):
    """libadwaita's colour variables (1.6 and later), KLART's values."""
    return {
        "accent-color": strong(c), "accent-bg-color": strong(c) if dark else c["accent"],
        "accent-fg-color": c["paper"],
        "window-bg-color": c["paper"], "window-fg-color": c["ink"],
        "view-bg-color": c["paper"], "view-fg-color": c["ink"],
        "headerbar-bg-color": c["tabs"], "headerbar-fg-color": c["ink"],
        "headerbar-backdrop-color": c["tabs"], "headerbar-border-color": c["tabs"],
        "sidebar-bg-color": c["panel"], "sidebar-fg-color": c["ink"], "sidebar-backdrop-color": c["panel"],
        "secondary-sidebar-bg-color": c["panel"], "secondary-sidebar-fg-color": c["ink"],
        "card-bg-color": c["panel"], "card-fg-color": c["ink"],
        "popover-bg-color": c["paper"], "popover-fg-color": c["ink"],
        "dialog-bg-color": c["paper"], "dialog-fg-color": c["ink"],
        "warning-color": c["warn"], "error-color": c["danger"], "destructive-bg-color": c["danger"],
        "klart-sel": c["sel"], "klart-ink": c["ink"],
    }


def window_controls(c, glyph):
    """GTK 4's own title-bar buttons (the game library, Ljud) like KLART's GTK 3 ones: three
    glyphs with no circle or square behind them, a quiet tone on hover and red only for Stäng.
    libadwaita draws its circle on the image, so the image is cleared too."""
    return "\n".join([
        "windowcontrols > button, windowcontrols > button > image { background: none; border: none; "
        "box-shadow: none; border-radius: 0; }",
        f"windowcontrols > button {{ min-width: {glyph}px; min-height: {glyph}px; padding: 0; margin: 0 1px; "
        f"color: {c['dim']}; }}",
        f"windowcontrols > button:hover {{ background-color: {c['sel']}; color: {c['ink']}; }}",
        f"windowcontrols > button.close:hover {{ background-color: {_rgba(c['danger'], 0.16)}; color: {c['ink']}; }}",
    ])


def gtk4_plain(c, dark):
    """GTK 4 programs without libadwaita (Ljud, pavucontrol) use GTK's own theme, whose colours are
    written into its rules: its names alone changed nothing, and in a dark theme Ljud was white with
    the open tab's name in white on it. So the surfaces and controls are given here, as chrome.css
    gives them to GTK 3 programs. The game library has its own (emu_css)."""
    accent, soft = strong(c) if dark else c["accent"], _rgba(c["ink"], 0.08)
    names = {"accent_color": strong(c), "accent_bg_color": accent, "accent_fg_color": c["paper"],
             "window_bg_color": c["panel"], "window_fg_color": c["ink"], "view_bg_color": c["paper"],
             "view_fg_color": c["ink"], "headerbar_bg_color": c["tabs"], "headerbar_fg_color": c["ink"],
             "popover_bg_color": c["paper"], "popover_fg_color": c["ink"], "dialog_bg_color": c["panel"],
             "card_bg_color": c["paper"], "borders": c["line"], "theme_selected_bg_color": c["sel"],
             "theme_selected_fg_color": c["ink"]}
    own = "button:not(.flat):not(.color):not(.suggested-action):not(.destructive-action):not(.close):not(.minimize):not(.maximize)"
    rules = (
        ("", f"background-color: {c['panel']}; color: {c['ink']};"),
        ("headerbar, .titlebar", f"background: {c['tabs']}; color: {c['ink']}; border-color: transparent; box-shadow: none;"),
        ("notebook, notebook > stack, textview, textview text, list, listview, columnview, columnview > listview, "
         "treeview, iconview, .view", f"background-color: {c['paper']}; color: {c['ink']};"),
        ("notebook > header", f"background-color: {c['tabs']}; border-color: transparent;"),
        ("notebook > header > tabs > tab", f"color: {c['muted']};"),
        ("notebook > header > tabs > tab:checked", f"box-shadow: inset 0 -2px {c['mark']}; color: {c['ink']};"),
        (own, f"background-image: none; background-color: {soft}; border-color: transparent; color: {c['ink']}; box-shadow: none;"),
        (f"{own}:hover, {own}:checked, {own}:active", f"background-color: {c['sel']};"),
        (f"{own}:disabled", f"color: {_rgba(c['ink'], 0.5)};"),
        ("entry, spinbutton", f"background-color: {c['paper']}; color: {c['ink']}; border-color: {c['line']}; "
                              f"caret-color: {c['ink']};"),
        ("entry:disabled, spinbutton:disabled", f"color: {_rgba(c['ink'], 0.5)};"),
        ("entry:focus-within, spinbutton:focus-within", f"box-shadow: inset 0 -2px {c['mark']}; outline-color: transparent;"),
        ("placeholder", f"color: {c['muted']}; opacity: 1;"),
        ("check, radio", f"background-image: none; background-color: {c['paper']}; border-color: {c['muted']}; "
                         f"color: {c['paper']}; box-shadow: none;"),
        ("check:checked, radio:checked, check:indeterminate, radio:indeterminate",
         f"background-color: {accent}; border-color: {accent}; color: {c['paper']};"),
        ("switch", f"background-image: none; background-color: {_rgba(c['ink'], 0.12)}; border-color: transparent; border-radius: 0;"),
        ("switch > slider", f"background-image: none; background-color: {c['dim']}; border-color: transparent; "
                            "border-radius: 0; box-shadow: none;"),
        ("switch:checked", f"background-color: {accent};"),
        ("switch:checked > slider", f"background-color: {c['paper']};"),
        ("scale > trough, progressbar > trough, levelbar > trough",
         f"background-image: none; background-color: {_rgba(c['ink'], 0.16)}; border-color: transparent;"),
        ("scale > trough > highlight, progressbar > trough > progress, levelbar > trough > block.filled",
         f"background-image: none; background-color: {accent}; border-color: transparent;"),
        ("scale > trough > slider", f"background-image: none; background-color: {accent}; border-color: {c['paper']}; "
                                    "border-radius: 50%; box-shadow: none;"),
        ("row:selected, .view:selected, textview text > selection, entry > text > selection, label > selection, "
         "listview > row:selected", f"background-color: {picked(c, dark)}; color: {c['ink']};"),
        (".dim-label, .dimmed, .subtitle, scale > marks", f"opacity: 1; color: {c['muted']};"),
        ("*:link, button.link", f"color: {accent};"),
        ("separator", f"background-color: {c['line']};"),
        ("frame, .frame", f"border-color: {c['line']};"),
        ("popover > contents", f"background-color: {c['paper']}; color: {c['ink']}; border-color: {c['line']}; box-shadow: none;"),
        ("popover modelbutton:hover, popover modelbutton:selected", f"background-color: {c['sel']}; color: {c['ink']};"),
        ("scrollbar", "background-color: transparent; border-color: transparent;"),
        ("scrollbar > range > trough > slider", f"background-color: {_rgba(c['ink'], 0.3)};"),
    )
    here = "window:not(.emu)"

    def where(parts):
        return ", ".join(f"{here} {part}".rstrip() for part in parts.split(", "))
    return "\n".join([*(f"@define-color {name} {value};" for name, value in names.items()),
                      *(f"{where(parts)} {{ {look} }}" for parts, look in rules),
                      "button, entry, spinbutton, dropdown > button, combobox > box > button, popover > contents, "
                      "notebook > header > tabs > tab, list, listview, frame { border-radius: 0; }"])


def _rgba(color, alpha):
    r, g, b = _rgb(color)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def emu_css(dark, tint=None, glass=False):
    """The game library (emu, window.emu) as in the refined mockup: a typographic list straight
    on the window, air between rows instead of lines, the system small and quiet below the name,
    star, play and the emulator menu only on the row in use or under the pointer. A side
    panel of plain text, no counts, square like every KLART window. With glass, the window is
    frosted like KLART's own (Wayfire blurs behind app_id se.edtau.Emu)."""
    c = tinted(dark, tint)
    layers = glass_layers(dark)  # The guard: emu does not know the picture behind it.
    window = _rgba(c["paper"], layers["window"]) if glass else c["paper"]
    panel = _rgba(c["panel"], layers["panel"]) if glass else c["panel"]
    return "\n".join([
        f"window.emu, window.emu .background {{ background-color: {window}; }}",
        "window.emu headerbar { background: transparent; box-shadow: none; border: none; }",
        "window.emu, window.emu.csd, window.emu * { border-radius: 0; }",
        f"window.emu .navigation-sidebar {{ background-color: {panel}; padding: 18px 10px; }}",
        f"window.emu .navigation-sidebar > row {{ padding: 9px 12px; margin: 1px 0; font-size: {TEXT['body']}px; }}",
        "window.emu .navigation-sidebar .count { opacity: 0; }",
        # KLART LUGNT: the side panel ends where its tone ends, with no line beside it.
        "window.emu separator, window.emu paned > separator { background: transparent; box-shadow: none; }",
        "window.emu .navigation-sidebar, window.emu .sidebar-pane { border: none; box-shadow: none; }",
        # The title and the search in the header, as in KLART's own windows: the title as theirs,
        # the search bar under it without a line or a box of its own.
        f"window.emu headerbar .title {{ font-size: {TEXT['caption']}px; font-weight: 600; color: {c['ink']}; }}",
        f"window.emu:backdrop headerbar .title {{ color: {c['dim']}; }}",
        "window.emu searchbar > revealer > box { background: transparent; border: none; box-shadow: none; "
        "padding: 0 18px 8px; }",
        f"window.emu searchentry {{ min-height: 36px; padding: 0 12px; font-size: {TEXT['body']}px; }}",
        "window.emu list.games { background: transparent; box-shadow: none; border: none; }",
        "window.emu list.games > row { background: transparent; border: none; box-shadow: none; "
        "padding: 13px 4px; }",
        f"window.emu list.games > row label.title {{ font-size: {TEXT['reading']}px; font-weight: 500; }}",
        f"window.emu list.games > row label.subtitle {{ font-size: {TEXT['caption']}px; font-weight: 400; color: {c['muted']}; "
        "opacity: 1; }",
        f"window.emu list.games > row:hover {{ background-color: {_rgba(c['ink'], 0.05)}; }}",
        "window.emu list.games > row:selected { background-color: var(--klart-sel); }",
        "window.emu list.games button.favorite, window.emu list.games button.play { min-width: 36px; min-height: 36px; }",
        f"window.emu list.games button.favorite {{ color: {c['muted']}; }}",
        "window.emu list.games menubutton.more, window.emu list.games button.play, "
        "window.emu list.games button.favorite:not(:checked) { opacity: 0; transition: opacity 120ms; }",
        "window.emu list.games > row:hover menubutton.more, window.emu list.games > row:selected menubutton.more, "
        "window.emu list.games menubutton.more:focus-within, window.emu list.games > row:hover button, "
        "window.emu list.games > row:selected button, window.emu list.games button:focus, "
        "window.emu list.games > row:hover button.favorite:not(:checked), "
        "window.emu list.games > row:selected button.favorite:not(:checked) { opacity: 1; }",
    ])


def gtk4_css(dark, tint=None, glass=False):
    """libadwaita and GTK 4 programs (the game library, among others) in KLART's colours:
    one restrained accent instead of Adwaita blue, the same surfaces and lines as KLART.
    Written again when KLART turns light or dark; programs started after that follow."""
    values = _gtk4_names(tinted(dark, tint), dark)
    return "\n".join([
        GTK4_MARK,
        ":root { " + " ".join(f"--{name}: {value};" for name, value in values.items()) + " }",
        "row:selected, .navigation-sidebar > row:selected { background-color: var(--klart-sel); "
        "color: var(--klart-ink); }",
        "row:selected:hover { background-color: var(--klart-sel); }",
        "* { font-family: Inter, sans-serif; }",
        gtk4_plain(tinted(dark, tint), dark),
        window_controls(tinted(dark, tint), DERIVED["glyph_inner"]),
        emu_css(dark, tint, glass),
        "",
    ])


# VSCodium: two colour themes from the same palette, shipped as a built-in extension.
CODIUM = {False: "KLART Dag", True: "KLART Natt"}
CODIUM_SCOPES = tuple(f"[{name}]" for name in CODIUM.values())  # As settings.json names one theme.
_CODIUM_GROUPS = {
    "paper": "editor.background editorGutter.background tab.activeBackground input.background dropdown.background "
             "editorWidget.background quickInput.background terminal.background",
    "panel": "sideBar.background activityBar.background editor.lineHighlightBackground titleBar.activeBackground "
             "titleBar.inactiveBackground panel.background editorHoverWidget.background breadcrumb.background "
             "statusBar.background statusBar.noFolderBackground",
    "ink": "foreground editor.foreground sideBar.foreground tab.activeForeground titleBar.activeForeground "
           "input.foreground menu.foreground list.activeSelectionForeground terminal.foreground quickInputList.focusForeground",
    "tabs": "editorGroupHeader.tabsBackground tab.inactiveBackground menu.background",
    "muted": "editorLineNumber.foreground editorWhitespace.foreground activityBar.inactiveForeground "
             "tab.inactiveForeground descriptionForeground statusBar.foreground",
    "line": "sideBar.border panel.border tab.border input.border editorGroup.border titleBar.border activityBar.border "
            "statusBar.border editorIndentGuide.background1",
    "sel": "list.activeSelectionBackground list.hoverBackground "
           "list.inactiveSelectionBackground quickInputList.focusBackground",
    "accent": "editorCursor.foreground editorLineNumber.activeForeground focusBorder tab.activeBorderTop "
              "activityBar.foreground activityBar.activeBorder progressBar.background textLink.foreground "
              "button.background badge.background",
    "mark": "button.hoverBackground list.highlightForeground",
}


CODIUM_NO_LINES = ("sideBar.border", "panel.border", "tab.border", "input.border", "editorGroup.border",
                   "titleBar.border", "activityBar.border", "statusBar.border", "tab.activeBorderTop",
                   "activityBar.activeBorder", "editorGroupHeader.tabsBorder", "sideBarSectionHeader.border",
                   "panelSectionHeader.border")


def codium_theme(dark):
    """A VSCodium colour theme: KLART's surfaces, quiet syntax colours (the same as Geany's)."""
    c, k = colors(dark), code(dark)
    ui = {key: c[token] for token, keys in _CODIUM_GROUPS.items() for key in keys.split()}
    # KLART LUGNT: the parts are told apart by their surfaces, not by lines between them. The
    # indent guides stay (they help to read code) and so does the keyboard's focus border.
    for key in CODIUM_NO_LINES:
        ui[key] = "#00000000"
    ui.update({"button.foreground": c["paper"], "badge.foreground": c["paper"],
               "editor.findMatchBackground": c["warn"] + "55",
               "editor.selectionBackground": picked(c, dark), "editor.inactiveSelectionBackground": picked(c, dark) + "88",
               "editor.selectionHighlightBackground": c["mark"] + "33",
               # The parts VSCodium otherwise paints in its own blue: banners (Restricted Mode),
               # the status bar's highlighted items, bracket and word highlights, scroll bars.
               "banner.background": c["sel"], "banner.foreground": c["ink"], "banner.iconForeground": c["accent"],
               "statusBarItem.remoteBackground": c["panel"], "statusBarItem.remoteForeground": c["accent"],
               "statusBarItem.prominentBackground": c["sel"], "statusBarItem.prominentForeground": c["ink"],
               "statusBarItem.hoverBackground": c["sel"], "statusBarItem.prominentHoverBackground": c["sel"],
               "editorBracketMatch.background": c["sel"], "editorBracketMatch.border": c["line"],
               "editor.wordHighlightBackground": c["mark"] + "22",
               "editor.wordHighlightStrongBackground": c["mark"] + "33",
               "scrollbarSlider.background": c["muted"] + "33", "scrollbarSlider.hoverBackground": c["muted"] + "55",
               "scrollbarSlider.activeBackground": c["muted"] + "77",
               "editorWidget.border": c["line"], "widget.shadow": "#00000018",
               "welcomePage.tileBackground": c["panel"], "welcomePage.tileHoverBackground": c["sel"],
               "welcomePage.tileBorder": c["line"], "walkThrough.embeddedEditorBackground": c["panel"],
               "editorUnicodeHighlight.border": c["line"], "editorUnicodeHighlight.background": "#00000000",
               # Brackets in the code's own quiet colours, not VSCodium's gold, pink and bright blue.
               "editorLineNumber.dimmedForeground": c["dim"],
               **{f"editorBracketHighlight.foreground{n}": k[name] for n, name in
                  enumerate(("function", "type", "preprocessor", "function", "type", "preprocessor"), 1)},
               "editorBracketHighlight.unexpectedBracket.foreground": k["error"]})
    scopes = (("comment, punctuation.definition.comment", k["comment"], "italic"),
              ("keyword, storage, keyword.control", k["keyword"], ""),
              ("string, string.quoted, markup.inline.raw", k["string"], ""),
              ("constant, constant.numeric, constant.language", k["number"], ""),
              ("entity.name.function, support.function, meta.function-call", k["function"], ""),
              ("entity.name.type, support.type, entity.name.class, markup.heading", k["type"], ""),
              ("meta.preprocessor, entity.name.tag", k["preprocessor"], ""),
              ("variable, variable.parameter", c["ink"], ""),
              ("invalid, markup.deleted", k["error"], ""))
    return {"name": CODIUM[dark], "type": "dark" if dark else "light", "colors": ui,
            "tokenColors": [{"scope": scope.split(", "), "settings": {"foreground": fg, "fontStyle": style}}
                            for scope, fg, style in scopes]}


def codium_custom():
    """The colour theme in VSCodium: (its colours, its code), each under the name of KLART's own
    day and night there, for settings.json. The extension that comes with KLART has KLART's own
    colours only; without a theme there is nothing to add. VSCodium follows the file while it runs."""
    if not THEME:
        return {}, {}
    themes = {scope: codium_theme(dark) for scope, dark in zip(CODIUM_SCOPES, CODIUM)}
    return ({name: theme["colors"] for name, theme in themes.items()},
            {name: {"textMateRules": theme["tokenColors"]} for name, theme in themes.items()})


def codium_extension():
    """package.json of the built-in theme extension."""
    return {"name": "klart-theme", "displayName": "KLART", "description": "KLART Dag och Natt",
            "version": "1.0.0", "publisher": "klart", "engines": {"vscode": "^1.80.0"},
            "categories": ["Themes"],
            "contributes": {"themes": [{"label": CODIUM[False], "uiTheme": "vs", "path": "./themes/dag.json"},
                                       {"label": CODIUM[True], "uiTheme": "vs-dark", "path": "./themes/natt.json"}]}}


def choose(name):
    """The theme Inställningar chose (preferences "theme"). KLART_THEME in the environment wins,
    for the screenshot tour and for trying a theme in one program."""
    return use(_os.environ.get("KLART_THEME") or name or "")


def preview_svg(key, dark, width=96, height=54):
    """A small picture of a theme for Inställningar: its background, a window with a title bar,
    a side panel with the chosen line, text, a button in the accent and a focus mark."""
    theme = THEMES.get(key)
    if theme:
        c = dict(zip(NAMES, theme.get("dark", theme["light"]) if dark or theme.get("dark_only") else theme["light"]))
        nav, flat = theme["nav"], theme["flat"]
    else:
        c = dict(_STANDARD["DARK"] if dark else _STANDARD["LIGHT"])
        nav, flat = _STANDARD["NAV"], _STANDARD["FLAT"]
    shapes = [("0", "0", width, height, flat), (8, 7, 80, 40, c["paper"]), (8, 7, 80, 6, nav),
              (8, 13, 18, 34, c["panel"]), (10, 17, 14, 4, c["sel"]), (31, 18, 40, 3, c["ink"]),
              (31, 24, 30, 2, c["muted"]), (31, 29, 34, 2, c["muted"]), (31, 37, 14, 5, c["accent"])]
    rects = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{f}"/>' for x, y, w, h, f in shapes)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            f'{rects}<rect x="8.5" y="7.5" width="79" height="39" fill="none" stroke="{c["line"]}"/>'
            f'<circle cx="78" cy="39.5" r="3" fill="{c["mark"]}"/></svg>')


def theme_colours(key, dark):
    """(the twelve colours, title bar colour, background) of a theme as Inställningar shows it:
    the dark side for a theme that is always dark."""
    theme = THEMES.get(key)
    if theme:
        c = dict(zip(NAMES, theme.get("dark", theme["light"]) if dark or theme.get("dark_only") else theme["light"]))
        return c, theme["flat"]
    return dict(_STANDARD["DARK"] if dark else _STANDARD["LIGHT"]), _STANDARD["FLAT"]


def preview_large_svg(key, dark, width=320, height=200):
    """KLART LUFT 2.0's one large preview in Inställningar → Färgtema: Utforskaren in the theme's
    own colours as it will look, with the combined header, the side panel with the current place
    (tinted, a thin accent line), Systemmappar and Mappar with thin folders, and the background."""
    c, flat = theme_colours(key, dark)
    sx, sy = width / 320, height / 200

    def r(x, y, w, h, fill, extra=""):
        return f'<rect x="{x * sx:.1f}" y="{y * sy:.1f}" width="{w * sx:.1f}" height="{h * sy:.1f}" fill="{fill}"{extra}/>'

    def folder(x, y):  # The thin folder of icons.svg, 16 wide.
        return (f'<path transform="translate({x * sx:.1f} {y * sy:.1f}) scale({sx * 0.47:.3f} {sy * 0.47:.3f})" '
                f'd="M7 14a3 3 0 0 1 3-3h8.4a2.5 2.5 0 0 1 1.8.8l2.6 2.7h15.2a3 3 0 0 1 3 3v19a3 3 0 0 1-3 3H10'
                f'a3 3 0 0 1-3-3zM7 19.5h34" fill="none" stroke="{c["muted"]}" stroke-width="2.6" '
                f'stroke-linejoin="round"/>')
    shade = "#000000"
    parts = [r(0, 0, 320, 200, flat),
             r(22, 17, 280, 170, shade, ' fill-opacity="0.18" rx="4"'),  # The soft shadow.
             r(20, 14, 280, 170, c["paper"], ' rx="3"'),
             r(20, 14, 280, 22, c["tabs"]),
             r(20, 14, 280, 4, c["tabs"], ' rx="3"'),
             r(130, 23, 38, 4, c["ink"]), r(171, 23, 26, 4, c["muted"]),           # Hem · Utforskaren
             r(30, 23, 6, 4, c["muted"]), r(40, 23, 6, 4, c["muted"]),             # ← →
             r(238, 22, 6, 6, c["muted"]), r(252, 24, 6, 2, c["muted"]),           # search, Mer
             r(270, 24, 6, 2, c["dim"]), r(280, 22, 6, 6, c["dim"]), r(290, 22, 6, 6, c["dim"]),
             r(20, 36, 66, 148, c["panel"]),
             r(24, 44, 58, 11, mix(c["panel"], c["accent"], 0.14)), r(24, 44, 1.5, 11, c["accent"]),
             r(30, 48, 5, 4, c["ink"]), r(39, 48, 22, 3.5, c["ink"])]
    for n in range(1, 6):
        parts.append(r(30, 48 + n * 13, 18 + (n * 7) % 14, 3, c["muted"]))
    for n in range(3):
        parts.append(r(30, 136 + n * 13, 20, 3, c["muted"]))
    parts += [r(98, 46, 34, 3, c["muted"]), r(98, 112, 22, 3, c["muted"])]   # Systemmappar, Mappar
    for n, w in enumerate((26, 18, 20, 12)):
        x = 100 + n * 40
        parts += [folder(x, 54), r(x + 12 - w / 2, 80, w, 3, c["ink"])]
    parts += [folder(100, 120), r(98, 146, 28, 3, c["ink"]),
              r(244, 166, 46, 11, c["accent"]), r(252, 170, 30, 3, c["paper"])]        # A button.
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">{"".join(parts)}</svg>')


GTK3_MARK = "/* KLART: colour theme from desktop/palette.py, written by the desktop. */"
GTK3_FILES = (("gtk.css", False), ("gtk-dark.css", True), ("gtk-office-dark.css", True))


def gtk_theme_name():
    """The GTK theme other programs use: KLART, or KLART-c64 and so on for a colour theme."""
    return f"KLART-{THEME}" if THEME else "KLART"


def gtk3_css(name, dark, tint=None):
    """One file of a colour theme's GTK 3 theme (~/.local/share/themes/KLART-<theme>): KLART's own
    file, then the theme's colours under the names it uses. A GTK theme sits below a program's own
    CSS, so KLART's windows keep theirs and nothing is left behind when the theme changes."""
    c = tinted(dark, tint)
    names = {"paper": c["paper"], "ink": c["ink"], "panel": c["panel"], "line": c["line"], "mark": c["mark"],
             "chosen": c["sel"], "picked": picked(c, dark), "muted": c["muted"], "accent": strong(c), "theme_bg_color": c["panel"], "theme_fg_color": c["ink"],
             "theme_base_color": c["paper"], "theme_text_color": c["ink"], "theme_selected_bg_color": c["sel"],
             "theme_selected_fg_color": c["ink"]}
    return (GTK3_MARK + "\n" + f'@import url("file:///usr/share/themes/KLART/gtk-3.0/{name}");\n'
            + "".join(f"@define-color {key} {value};\n" for key, value in names.items()))


# KLART_THEME=c64 and the others in THEMES: for trying a theme in one program, or the tour.
import os as _os  # noqa: E402
use(_os.environ.get("KLART_THEME", ""))
