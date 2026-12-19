"""KLART's colours and type in one place. No GTK, so every part can share it and tests can compare.

The workspace, the GTK theme for programs, Labwc's title bars, search, the lock screen and
the terminal all take their colours from here, so the desktop looks like one thing.
"""

NAMES = ("paper", "ink", "line", "muted", "panel", "tabs", "sel", "accent", "dim", "mark")
LIGHT = dict(zip(NAMES, ("#ffffff", "#202a30", "#dce1e3", "#52616b", "#f6f8f8",
                         "#edf0f1", "#dfeaed", "#274e5b", "#627179", "#376472")))
DARK = dict(zip(NAMES, ("#1c2226", "#ecf0f1", "#384349", "#b3c0c6", "#222b30",
                        "#182025", "#344a52", "#b9dbe4", "#a6b3b8", "#97c5d1")))
NAV = "#304e58"  # Title bars and the sidebar marker, the same in light and dark.
FRAME = "#87959c"  # Window and menu borders against white.
SANS, MONO = "Inter", "JetBrains Mono"

# The terminal is always dark: a quiet palette built from the same blue-green.
TERMINAL = {
    "background": "1c2226", "foreground": "dfe5e7",
    "regular0": "2a3439", "regular1": "d08770", "regular2": "a3be8c", "regular3": "ebcb8b",
    "regular4": "81a1c1", "regular5": "b48ead", "regular6": "88c0d0", "regular7": "d8dee0",
    "bright0": "4c5a61", "bright1": "e0a08a", "bright2": "b8d0a2", "bright3": "f0d9a6",
    "bright4": "97b7d4", "bright5": "c6a3c0", "bright6": "a3d3e0", "bright7": "f2f5f6",
    "selection-background": "344a52", "selection-foreground": "ecf0f1",
}


def colors(dark):
    return DARK if dark else LIGHT


def hex8(color, alpha="ff"):
    """#rrggbb as rrggbbaa, the form fuzzel wants."""
    return color.lstrip("#") + alpha


def fuzzel_args(dark, prompt, placeholder=""):
    """Search and menus: the workspace's colours and type, square, quiet, no icons."""
    c = colors(dark)
    args = [
        "--font", f"{SANS}:size=12",
        "--prompt", prompt,
        "--background-color", hex8(c["paper"]),
        "--text-color", hex8(c["ink"]),
        "--prompt-color", hex8(c["muted"]),
        "--input-color", hex8(c["ink"]),
        "--match-color", hex8(c["mark"]),
        "--selection-color", hex8(c["sel"]),
        "--selection-text-color", hex8(c["ink"]),
        "--selection-match-color", hex8(c["accent"]),
        "--border-color", hex8(c["line"]),
        "--border-width", "1",
        "--border-radius", "0",
        "--width", "52",
        "--lines", "12",
        "--horizontal-pad", "24",
        "--vertical-pad", "16",
        "--inner-pad", "10",
        "--no-icons",
    ]
    if placeholder:
        args += ["--placeholder", placeholder, "--placeholder-color", hex8(c["dim"])]
    return args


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
