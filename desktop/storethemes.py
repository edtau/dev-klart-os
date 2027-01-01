"""KLART's look for the programs in the store (Program → Hämta fler). No GTK here.

Each program has its own way to be themed, so each gets the smallest change that works and
nothing a person set themselves is overwritten:

- GTK 3 (Thunderbird, Inkscape, Audacity's widgets, Xarchiver) and GTK 4 (Diskar) already follow
  KLART through gtk-3.0/settings.ini and gtk-4.0/gtk.css. Nothing to write.
- Qt (Pencil2D, KeePassXC, OBS Studio) takes KLART's palette from qt5ct/qt6ct, which KLART writes,
  when the program uses its platform style: KeePassXC "classic", OBS "System".
- Zathura, Krita, GIMP, Audacity's tracks and Blender have their own colour settings: KLART
  writes its colours there, in files or keys KLART owns, and points the program at them once.
- Git and SuperTuxKart have no window to theme (a command and a game with its own look).

Every function takes the existing text and returns the new text (write_ini in model.py), or
returns the text to write in a file KLART owns.
"""
import configparser
import re
import struct
from pathlib import Path

import catalog
import palette
from model import installed

DPKG = "/var/lib/dpkg/status"
MARK = "KLART"  # The name of KLART's theme or colour scheme in each program.


def _rgb(color):
    return ",".join(str(v) for v in palette._rgb(color))


# Zathura (PDF) -----------------------------------------------------------------------------

def zathura_colors(dark, tint=None):
    """~/.config/zathura/klart-colors, included from zathurarc: KLART's surfaces and text.
    The page itself keeps its own colours (recolor off), as a document should."""
    c = palette.tinted(dark, tint)
    pairs = {
        "default-bg": c["panel"], "default-fg": c["ink"],
        "statusbar-bg": c["tabs"], "statusbar-fg": c["muted"],
        "inputbar-bg": c["paper"], "inputbar-fg": c["ink"],
        "notification-bg": c["paper"], "notification-fg": c["ink"],
        "notification-error-bg": c["paper"], "notification-error-fg": c["danger"],
        "notification-warning-bg": c["paper"], "notification-warning-fg": c["warn"],
        "completion-bg": c["paper"], "completion-fg": c["ink"],
        "completion-highlight-bg": c["sel"], "completion-highlight-fg": c["ink"],
        "completion-group-bg": c["tabs"], "completion-group-fg": c["muted"],
        "index-bg": c["paper"], "index-fg": c["ink"],
        "index-active-bg": c["sel"], "index-active-fg": c["ink"],
        "highlight-color": c["mark"] + "", "highlight-active-color": c["accent"],
    }
    lines = ["# KLART: written by KLART, again at each light and dark switch. Your own settings go in zathurarc."]
    lines += [f'set {key} "{value}"' for key, value in pairs.items()]
    lines += ['set font "Inter 11"', "set recolor false", "set guioptions sv"]
    return "\n".join(lines) + "\n"


def zathurarc(existing=""):
    """zathurarc: include KLART's colours once, first, so the person's own lines still win."""
    if re.search(r"^\s*include\s+klart-colors\s*$", existing, re.M):
        return existing
    return "include klart-colors\n" + existing


# INI files (KeePassXC, Audacity, OBS, Krita) ---------------------------------------------------

def _ini_set(existing, section, key, value, only_if=None):
    """Set one key in an INI text, keeping every other line as it is. only_if: the key is changed
    only while it is missing or one of these values (a person's own choice stays)."""
    lines = existing.splitlines()
    out, in_section, done, seen_section = [], False, False, False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if in_section and not done:
                out.append(f"{key}={value}")
                done = True
            in_section = stripped[1:-1] == section
            seen_section = seen_section or in_section
        elif in_section and "=" in stripped and stripped.split("=", 1)[0].strip() == key:
            current = stripped.split("=", 1)[1].strip()
            if only_if is not None and current not in only_if:
                return existing
            if not done:
                out.append(f"{key}={value}")
                done = True
            continue
        out.append(line)
    if in_section and not done:
        out.append(f"{key}={value}")
        done = True
    if not seen_section:
        if out and out[-1].strip():
            out.append("")
        out += [f"[{section}]", f"{key}={value}"]
    return "\n".join(out) + "\n"


def pitivi(existing, dark):
    """Pitivi (on the ISO) asks GTK for its dark variant by its own setting, which starts on:
    light or dark with KLART instead."""
    return _ini_set(existing, "user-interface", "use-dark-theme", "True" if dark else "False",
                    only_if=("True", "False"))


def keepassxc(existing=""):
    """KeePassXC's own themes ignore the desktop; "classic" uses the platform style, which is
    KLART's through Qt's GTK platform theme. Only set while the person has not chosen."""
    return _ini_set(existing, "GUI", "ApplicationTheme", "classic", only_if=("auto",))


def audacity(existing, dark, version=None):
    """Audacity's tracks and meters use its own themes: light or dark with KLART, never over
    a theme the person picked (classic, high-contrast, custom). The "What's new" window that
    covers Audacity at first start stays away; ticking it back on in Audacity is kept.

    A new audacity.cfg without a version makes Audacity run its upgrade steps, which forget
    ShowSplashScreen: so on that first start the installed version (from dpkg) goes in too.
    After an update to a newer Audacity, its "What's new" shows once, as Audacity means it to."""
    text = _ini_set(existing, "GUI", "Theme", "dark" if dark else "light", only_if=("light", "dark"))
    text = _ini_set(text, "GUI", "ShowSplashScreen", "0", only_if=())
    if version and not re.search(r"^\[Version\]", text, re.M):
        for key, value in zip(("Major", "Minor", "Micro"), version):
            text = _ini_set(text, "Version", key, str(value), only_if=())
    return text


SOUNDS = "/usr/share/sounds/sf2/TimGM6mb.sf2"


def lmms(existing=""):
    """LMMS plays a MIDI song with a sound library it has to be told of: without one it says at every import
    that its setup is not finished, and the song is silent. The library comes with it from KLART's store. Its
    settings do not open over it at the first start (configured). Its look and everything else are its own."""
    if not existing.strip():
        return f'<?xml version="1.0"?>\n<!DOCTYPE lmms-config-file>\n<lmms version="1.2.2" configversion="2">\n  <app configured="1"/>\n  <paths defaultsf2="{SOUNDS}"/>\n</lmms>\n'
    return re.sub(r'(<paths\b[^>]*\bdefaultsf2=)""', rf'\g<1>"{SOUNDS}"', existing, count=1)


def deb_version(package, status=DPKG):
    """(major, minor, micro) of an installed Debian package, or None: 3.7.3+dfsg-1 -> (3, 7, 3)."""
    found = re.match(r"(\d+)\.(\d+)(?:\.(\d+))?", installed(package, status))
    return (int(found[1]), int(found[2]), int(found[3] or 0)) if found else None


def obs(existing=""):
    """OBS Studio's System theme draws with the platform style, so KLART's colours through Qt.
    The auto-configuration wizard that OBS opens over itself at first start stays away
    (FirstRun, as OBS writes it after that start); it is in Verktyg whenever it is wanted."""
    text = _ini_set(existing, "Appearance", "Theme", "com.obsproject.System",
                    only_if=("com.obsproject.Yami.Original", "com.obsproject.Yami.Default"))
    return _ini_set(text, "General", "FirstRun", "true", only_if=()) if not existing.strip() else text


# Qt (Pencil2D on the ISO; KeePassXC and OBS from the store) ----------------------------------
# Qt 5 does not take colours from the GTK theme, so Pencil2D showed Qt's own blue. qt5ct (and
# qt6ct for Qt 6) reads a palette file: KLART writes its colours there, Fusion, Inter, and keeps
# GTK's file dialogs. klart-session sets QT_QPA_PLATFORMTHEME=qt5ct, which qt6ct answers too.

QT_MARK = "; KLART:"


def qt_palette(dark, tint=None):
    """qt5ct/qt6ct colour scheme: the 21 colour roles of QPalette, active, disabled, inactive."""
    c = palette.tinted(dark, tint)
    ink, paper, panel, tabs, line = c["ink"], c["paper"], c["panel"], c["tabs"], c["line"]
    faint = palette.mix(ink, panel, 0.55)
    mid = palette.mix(line, ink, 0.25)
    # WindowText, Button, Light, Midlight, Dark, Mid, Text, BrightText, ButtonText, Base, Window,
    # Shadow, Highlight, HighlightedText, Link, LinkVisited, AlternateBase, NoRole, ToolTipBase,
    # ToolTipText, PlaceholderText.
    def roles(text, sel_text):
        # No pure black or white anywhere (KLART's contrast discipline): BrightText is the paper,
        # the 3D shadow a deep shade of the ink.
        return [text, tabs, paper, panel, line, mid, text, paper, text, paper, panel,
                palette.mix(ink, "#000000", 0.5), c["sel"], sel_text, c["accent"], c["mark"], panel, panel, paper,
                ink, c["muted"]]
    groups = {"active_colors": roles(ink, ink), "inactive_colors": roles(ink, ink),
              "disabled_colors": roles(faint, faint)}
    lines = [f"{QT_MARK} written by KLART, again at each light and dark switch.", "[ColorScheme]"]
    lines += [f"{name}=" + ", ".join("#ff" + value.lstrip("#") for value in values) for name, values in groups.items()]
    return "\n".join(lines) + "\n"


def qt_style(dark, tint=None):
    """A thin KLART shell for Qt programs over Fusion (qt5ct/qt6ct's style sheet): the same tokens
    as KLART's own windows, design.py's measures and palette.py's colours. Calm fields and buttons
    with one line, the selection and focus in KLART's tones, the current tab marked from below as
    in KLART, thin scroll bars. Only looks: nothing that changes how a program works."""
    import design
    c = palette.tinted(dark, tint)
    radius, border, pad = 3, design.BORDER, design.DERIVED["button_inner"] // 4
    return f"""/* {QT_MARK[2:]} written by KLART from desktop/palette.py and design.py, again at each light and dark switch. */
QWidget {{ selection-background-color: {c['sel']}; selection-color: {c['ink']}; }}
QToolTip {{ color: {c['ink']}; background: {c['paper']}; border: {border}px solid {c['line']}; padding: 4px 6px; }}
QPushButton, QToolButton {{ background: {c['panel']}; color: {c['ink']}; border: {border}px solid {c['line']};
  border-radius: {radius}px; padding: {pad}px {design.VSPACE}px; min-height: {design.DERIVED['button_inner']}px; }}
QToolButton {{ background: transparent; border-color: transparent; padding: {pad}px; }}
QPushButton:hover, QToolButton:hover {{ background: {c['sel']}; }}
QPushButton:default, QPushButton:focus, QToolButton:focus {{ border-color: {c['accent']}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {c['muted']}; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {{ background: {c['paper']}; color: {c['ink']};
  border: {border}px solid {c['line']}; border-radius: {radius}px; padding: 2px 6px; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
  border-color: {c['accent']}; }}
QMenu {{ background: {c['paper']}; color: {c['ink']}; border: {border}px solid {c['line']}; padding: 4px; }}
QMenu::item {{ padding: 5px {design.VSPACE + 8}px; }}
QMenu::item:selected, QMenuBar::item:selected {{ background: {c['sel']}; color: {c['ink']}; }}
QMenu::separator {{ height: {design.VSPACE // 2}px; background: transparent; }}
QMenuBar {{ background: {c['tabs']}; color: {c['ink']}; }}
QTabBar::tab {{ background: transparent; color: {c['muted']}; padding: 6px {design.VSPACE}px; border: none; }}
QTabBar::tab:selected {{ color: {c['ink']}; border-bottom: 2px solid {c['mark']}; }}
QHeaderView::section {{ background: {c['panel']}; color: {c['muted']}; border: none;
  border-bottom: {border}px solid {c['line']}; padding: 4px 6px; }}
QScrollBar:vertical {{ width: 8px; background: transparent; }}
QScrollBar:horizontal {{ height: 8px; background: transparent; }}
QScrollBar::handle {{ background: {c['line']}; border-radius: 4px; min-height: 24px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: {c['muted']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
"""


def qtct(existing, colors, qt6=False, style=None):
    """qt5ct.conf or qt6ct.conf: KLART's palette, Fusion, Inter, GTK's dialogs and KLART's thin
    style sheet (qt_style). Written only while the file is KLART's or missing; once someone saves
    their own in qt5ct, it stays theirs."""
    if existing.strip() and not existing.startswith(QT_MARK):
        return existing
    font = "Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1" if qt6 else "Inter,10,-1,5,50,0,0,0,0,0"
    fixed = font.replace("Inter", "JetBrains Mono")
    return (f"{QT_MARK} written by KLART. Save your own in qt{'6' if qt6 else '5'}ct and KLART leaves it.\n"
            "[Appearance]\n"
            f"color_scheme_path={colors}\n"
            "custom_palette=true\n"
            "icon_theme=Adwaita\n"
            "standard_dialogs=gtk3\n"
            "style=Fusion\n\n"
            "[Fonts]\n"
            f'fixed="{fixed}"\n'
            f'general="{font}"\n\n'
            "[Interface]\n"
            "buttonbox_layout=3\n"
            "dialog_buttons_have_icons=0\n"
            "menus_have_icons=false\n"
            + (f"stylesheets={style}\n" if style else "")
            + "toolbutton_style=4\n"
            "underline_shortcut=1\n")


# Firefox (on the ISO) --------------------------------------------------------------------------
# Firefox draws its own tabs and fields. In each of its profiles KLART writes a userChrome.css
# with both palettes (Firefox follows light and dark by itself, while running), square corners,
# Inter, and in user.js the two settings that make Firefox read it and use KLART's title bar.

FIREFOX_MARK = "/* KLART:"
USERJS_START, USERJS_END = "// KLART start", "// KLART end"


def firefox_profiles(mozilla):
    """The profile folders listed in ~/.mozilla/firefox/profiles.ini."""
    try:
        text = (mozilla / "profiles.ini").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(text)
    except configparser.Error:
        return []
    found = []
    for section in parser.sections():
        path = parser.get(section, "Path", fallback="")
        if not section.startswith("Profile") or not path or ".." in Path(path).parts:
            continue
        relative = parser.get(section, "IsRelative", fallback="1") == "1"
        found.append(mozilla / path if relative else Path(path))
    return [p for p in found if p.is_dir()]


def _firefox_vars(c):
    return (f"--klart-paper: {c['paper']}; --klart-panel: {c['panel']}; --klart-tabs: {c['tabs']}; "
            f"--klart-ink: {c['ink']}; --klart-muted: {c['muted']}; --klart-line: {c['line']}; "
            f"--klart-sel: {c['sel']}; --klart-mark: {c['mark']};")


THUNDERBIRD_CSS = """
:root { --spaces-bg-color: var(--klart-tabs) !important; --layout-background-0: var(--klart-paper) !important;
  --layout-background-1: var(--klart-panel) !important; --layout-background-2: var(--klart-tabs) !important;
  --layout-border-0: var(--klart-line) !important; --button-border-radius: 0px !important;
  --sidebar-background-color: var(--klart-panel) !important; --selected-item-color: var(--klart-sel) !important; }
#spacesToolbar, #unifiedToolbar, unified-toolbar, #tabs-toolbar, #navigation-toolbox {
  background: var(--klart-tabs) !important; border-color: var(--klart-line) !important; }
button, .button, menulist, input, search-bar, .search-bar { border-radius: 0 !important; }
"""


def userchrome(existing, tint=None, app="firefox"):
    """chrome/userChrome.css: written only while it is KLART's or missing."""
    if existing.strip() and not existing.startswith(FIREFOX_MARK):
        return existing
    light, dark = palette.tinted(False, tint), palette.tinted(True, tint)
    extra = THUNDERBIRD_CSS if app == "thunderbird" else ""
    return f"""{FIREFOX_MARK} written by KLART, again when the colours change. Your own CSS: remove this line first. */
:root {{ {_firefox_vars(light)} }}
@media (prefers-color-scheme: dark) {{ :root {{ {_firefox_vars(dark)} }} }}
:root {{
  --tab-border-radius: 0px !important; --toolbarbutton-border-radius: 0px !important;
  --urlbar-icon-border-radius: 0px !important; --arrowpanel-border-radius: 0px !important;
  --panel-border-radius: 0px !important; --border-radius-small: 0px !important;
  --border-radius-medium: 0px !important; --border-radius-large: 0px !important;
  --toolbar-bgcolor: var(--klart-panel) !important; --toolbar-color: var(--klart-ink) !important;
  --lwt-accent-color: var(--klart-tabs) !important; --lwt-text-color: var(--klart-ink) !important;
  --tab-selected-bgcolor: var(--klart-paper) !important; --tab-selected-textcolor: var(--klart-ink) !important;
  --toolbar-field-background-color: var(--klart-paper) !important; --toolbar-field-color: var(--klart-ink) !important;
  --toolbar-field-focus-background-color: var(--klart-paper) !important;
  --toolbar-field-focus-border-color: var(--klart-mark) !important; --focus-outline-color: var(--klart-mark) !important;
  --arrowpanel-background: var(--klart-paper) !important; --arrowpanel-color: var(--klart-ink) !important;
  --chrome-content-separator-color: var(--klart-line) !important;
  font-family: Inter, sans-serif !important;
}}
#navigator-toolbox, #TabsToolbar {{ background: var(--klart-tabs) !important; border: 0 !important; }}
#nav-bar, #PersonalToolbar {{ background: var(--klart-panel) !important; box-shadow: none !important;
  border-top: 0 !important; border-bottom: 1px solid var(--klart-line) !important; }}
.tab-background {{ border-radius: 0 !important; box-shadow: none !important; margin-block: 0 !important; }}
.tab-background:is([selected], [multiselected]) {{ background: var(--klart-paper) !important;
  box-shadow: inset 0 2px var(--klart-mark) !important; }}
#urlbar-background, #searchbar, .urlbar-input-container, toolbarbutton, .toolbarbutton-1 > *,
menupopup, panel, .panel-arrowcontent {{ border-radius: 0 !important; }}
#urlbar-background {{ border: 1px solid var(--klart-line) !important; box-shadow: none !important; }}
{extra}"""


def firefox_userjs(existing, app="firefox"):
    """user.js: KLART's block, kept up to date; every other line stays. Firefox and Thunderbird
    read userChrome.css only with the first setting; the second puts their tabs under KLART's
    own title bar."""
    titlebar = ('user_pref("mail.tabs.drawInTitlebar", false);\n' if app == "thunderbird"
                else 'user_pref("browser.tabs.inTitlebar", 0);\n')
    block = (f"{USERJS_START}: written by KLART. Your own settings go outside this block.\n"
             'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);\n'
             + titlebar + f"{USERJS_END}\n")
    if USERJS_START in existing and USERJS_END in existing:
        before = existing[:existing.index(USERJS_START)]
        after = existing[existing.index(USERJS_END) + len(USERJS_END):].lstrip("\n")
        return before + block + after
    return block + existing


# mpv (on the ISO) ------------------------------------------------------------------------------
MPV_START, MPV_END = "# KLART start", "# KLART end"


def mpv(existing, dark):
    """mpv.conf: KLART's block for the on-screen controls and messages: Inter, KLART's colours, one
    quiet bar at the bottom. Every other line stays, and a line after the block wins."""
    c = palette.colors(True)  # Over a picture the controls are always on dark glass.
    block = (f"{MPV_START}: written by KLART. Your own settings go outside this block.\n"
             "osd-font='Inter'\n"
             "osd-font-size=28\n"
             "osd-border-size=1\n"
             f"osd-color='{c['ink']}'\n"
             f"osd-border-color='{c['paper']}'\n"
             "script-opts-append=osc-layout=bottombar\n"
             "script-opts-append=osc-seekbarstyle=bar\n"
             "script-opts-append=osc-boxalpha=40\n"
             f"{MPV_END}\n")
    if MPV_START in existing and MPV_END in existing:
        before = existing[:existing.index(MPV_START)]
        after = existing[existing.index(MPV_END) + len(MPV_END):].lstrip("\n")
        return before + block + after
    return block + existing


# foot (on the ISO, a reserve for KLART Terminal) -----------------------------------------------

FOOT_MARK = "# KLART:"


def foot_ini(existing, dark):
    """foot.ini in KLART Terminal's colours, light or dark, with KLART's title bar: written while
    the file is KLART's (or missing). A foot.ini of your own stays."""
    if existing.strip() and not existing.startswith(FOOT_MARK):
        return existing
    t, c = palette.terminal(dark), palette.colors(dark)
    bar, ink = c["tabs"].lstrip("#"), c["ink"].lstrip("#")
    colours = "\n".join(f"{key}={t[key]}" for key in (
        "background", "foreground", *(f"regular{n}" for n in range(8)), *(f"bright{n}" for n in range(8)),
        "selection-background", "selection-foreground"))
    return (f"{FOOT_MARK} written by KLART, light or dark with the desktop, as KLART Terminal. Your own\n"
            "# foot.ini: remove this first line and KLART leaves the file alone.\n"
            f"font={palette.MONO}:size=11,DejaVu Sans Mono:size=11\n"
            "pad=14x10\n"
            "title=Terminal\n\n"
            f"[cursor]\ncolor={t['background']} {t['cursor']}\n\n"
            f"[colors]\n{colours}\n\n"
            "[csd]\n"
            "# foot draws its own title bar under Wayfire, as KLART's GTK windows do: the title, then\n"
            "# minimise, maximise and close on the right, monochrome.\n"
            "preferred=client\nsize=26\n"
            f"font={palette.SANS}:size=9\n"
            f"color=ff{bar}\nbutton-width=34\nbutton-color=ff{ink}\n"
            f"button-minimize-color=ff{bar}\nbutton-maximize-color=ff{bar}\nbutton-close-color=ff{bar}\n"
            "border-width=0\n")


# MyPaint (on the ISO) --------------------------------------------------------------------------

def mypaint(existing, dark):
    """MyPaint asks GTK for its dark variant by its own setting, which starts on: light or dark
    with KLART instead. Every other setting in the file stays."""
    import json
    try:
        settings = json.loads(existing) if existing.strip() else {}
    except ValueError:
        return existing  # A file KLART cannot read stays as it is.
    if not isinstance(settings, dict):
        return existing
    settings["ui.dark_theme_variant"] = bool(dark)
    return json.dumps(settings, indent=2, ensure_ascii=False) + "\n"


def krita_colors(dark, tint=None):
    """A KDE colour scheme for Krita (~/.local/share/krita/color-schemes/KLART.colors). Krita
    reads only some groups; the rest keep Krita's defaults."""
    c = palette.tinted(dark, tint)
    view = {"BackgroundNormal": c["paper"], "BackgroundAlternate": c["panel"], "ForegroundNormal": c["ink"],
            "ForegroundInactive": c["muted"], "ForegroundActive": c["accent"], "ForegroundLink": c["mark"],
            "ForegroundVisited": c["mark"], "ForegroundNegative": c["danger"], "ForegroundNeutral": c["warn"],
            "ForegroundPositive": c["accent"], "DecorationFocus": c["mark"], "DecorationHover": c["line"]}
    window = dict(view, BackgroundNormal=c["panel"], BackgroundAlternate=c["tabs"])
    button = dict(view, BackgroundNormal=c["tabs"], BackgroundAlternate=c["panel"])
    selection = dict(view, BackgroundNormal=c["sel"], BackgroundAlternate=c["sel"], ForegroundNormal=c["ink"],
                     ForegroundActive=c["ink"])
    tooltip = dict(view, BackgroundNormal=c["ink"], ForegroundNormal=c["paper"])
    groups = {"Colors:View": view, "Colors:Window": window, "Colors:Button": button,
              "Colors:Selection": selection, "Colors:Tooltip": tooltip}
    text = ["[General]", f"Name={MARK}", "ColorScheme=" + MARK, "shadeSortColumn=false", ""]
    for group, values in groups.items():
        text.append(f"[{group}]")
        text += [f"{key}={_rgb(value)}" for key, value in values.items()]
        text.append("")
    text += ["[WM]", f"activeBackground={_rgb(c['tabs'])}", f"activeForeground={_rgb(c['ink'])}",
             f"inactiveBackground={_rgb(c['tabs'])}", f"inactiveForeground={_rgb(c['muted'])}", ""]
    return "\n".join(text)


def kritarc(existing=""):
    """Point Krita at KLART's scheme while it still uses one of its own defaults."""
    return _ini_set(existing, "theme", "Theme", MARK, only_if=("Krita dark", "Krita bright", "Krita darker",
                                                                 "Krita blender", "Krita neutral"))


# GIMP 3 ------------------------------------------------------------------------------------

GIMP_WELCOME = "show-welcome-dialog"  # Welcome → Create → Show on Start; checked by store CI.


def gimprc(existing="", dark=False, version=None):
    """GIMP 3 starts dark: its Default theme in KLART's light or dark, while the person keeps
    GIMP's Default (or System) theme. Another theme picked in GIMP stays.

    On a first start (no gimprc yet) its Welcome dialog stays away: GIMP 3.0 shows it when its
    config-version is missing or older than the GIMP running (a new install or an update), and
    at every start while Show on Start is on. After an update GIMP shows it once, as it means to."""
    first = not existing.strip()
    theme = re.search(r'^\(theme "([^"]*)"\)', existing, re.M)
    if theme and theme.group(1) not in ("Default", "System"):
        return existing
    lines = [line for line in existing.splitlines() if not re.match(r"\((theme|theme-color-scheme) ", line)]
    lines += ['(theme "Default")', f"(theme-color-scheme {'dark' if dark else 'light'})"]
    if first:
        if version:
            lines.append('(config-version "{}.{}.{}")'.format(*version))
        lines.append(f"({GIMP_WELCOME} no)")
    return "\n".join(lines) + "\n"


# Inkscape ----------------------------------------------------------------------------------

INKSCAPE_EMPTY = ('<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
                  '<inkscape version="1" xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" '
                  'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape">\n</inkscape>\n')


def inkscape(existing, dark):
    """Inkscape picks its own GTK theme and starts dark: KLART's GTK theme, light or dark with
    KLART, while the theme is unset or KLART's. A theme picked in Inkscape stays."""
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(existing or INKSCAPE_EMPTY)
    except ET.ParseError:
        return existing
    theme = next((g for g in root.findall("group") if g.get("id") == "theme"), None)
    if theme is None:
        theme = ET.SubElement(root, "group", {"id": "theme"})
    if theme.get("gtkTheme") not in (None, MARK):
        return existing
    # The welcome window covers Inkscape at first start; KLART has set its look already. Only
    # while Inkscape has not stored a choice of its own (Preferences → Interface → Windows).
    options = next((g for g in root.findall("group") if g.get("id") == "options"), None)
    if options is None:
        options = ET.SubElement(root, "group", {"id": "options"})
    if not any(g.get("id") == "boot" for g in options.findall("group")):
        ET.SubElement(options, "group", {"id": "boot", "enabled": "0"})
    flag = "1" if dark else "0"
    theme.set("gtkTheme", MARK)
    theme.set("defaultGtkTheme", MARK)
    theme.set("preferDarkTheme", flag)
    theme.set("darkTheme", flag)
    return '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


# Godot 4 -----------------------------------------------------------------------------------

GODOT_HEADER = '[gd_resource type="EditorSettings" format=3]\n\n[resource]\n'


def _godot_color(color):
    r, g, b = palette._rgb(color)
    return f"Color({r / 255:.4f}, {g / 255:.4f}, {b / 255:.4f}, 1)"


def godot(existing, dark, tint=None):
    """Godot's editor theme (~/.config/godot/editor_settings-4.8.tres) in KLART's colours, light
    or dark, square. Only while the person keeps Godot's Default or Light colour preset, or KLART's
    own custom colours (corner radius 0); a theme set up in Godot stays. Godot 4.6 and later name
    the colour preset color_preset (preset before)."""
    c = palette.tinted(dark, tint)
    want = {
        "interface/theme/color_preset": '"Custom"',
        "interface/theme/base_color": _godot_color(c["panel"]),
        "interface/theme/accent_color": _godot_color(c["mark"] if dark else c["accent"]),
        "interface/theme/contrast": "0.2" if dark else "-0.08",
        "interface/theme/corner_radius": "0",
    }
    text = existing if "[resource]" in existing else GODOT_HEADER
    head, _, body = text.partition("[resource]\n")
    lines = body.splitlines()
    found = {}
    for line in lines:
        key, sep, value = line.partition(" = ")
        if sep:
            found[key] = value
    preset = found.get("interface/theme/color_preset", found.get("interface/theme/preset", '"Default"')).strip('"')
    if preset not in ("Default", "Light") and not (preset == "Custom" and found.get("interface/theme/corner_radius") == "0"):
        return existing
    out = []
    for line in lines:
        key = line.partition(" = ")[0]
        out.append(f"{key} = {want.pop(key)}" if key in want else line)
    # New keys go in the [resource] section, before any later section.
    end = next((i for i, line in enumerate(out) if line.startswith("[")), len(out))
    while end > 0 and not out[end - 1].strip():
        end -= 1
    out[end:end] = [f"{key} = {value}" for key, value in want.items()]
    return head + "[resource]\n" + "\n".join(out).rstrip("\n") + "\n"


# Blender -----------------------------------------------------------------------------------

def blender_startup(dark, tint=None):
    """A startup script for Blender (scripts/startup/klart_theme.py): KLART's surfaces on the
    interface while the person keeps Blender's default theme. Applied when Blender starts; a theme
    the person loads afterwards is theirs until the next start."""
    c = palette.tinted(dark, tint)

    def rgb(color):
        r, g, b = palette._rgb(color)
        return f"({r / 255:.4f}, {g / 255:.4f}, {b / 255:.4f})"
    return f'''"""KLART: Blender in KLART's colours. Written by KLART at each light and dark switch."""
import bpy

PAPER, PANEL, TABS, INK, MUTED, SEL, MARK, LINE = {rgb(c["paper"])}, {rgb(c["panel"])}, {rgb(c["tabs"])}, \\
    {rgb(c["ink"])}, {rgb(c["muted"])}, {rgb(c["sel"])}, {rgb(c["mark"])}, {rgb(c["line"])}


def put(owner, name, value):
    """Set one theme colour; Blender versions differ in RGB or RGBA, so try both."""
    for candidate in (value, (*value, 1.0), value[:3]):
        try:
            setattr(owner, name, candidate)
            return
        except (AttributeError, TypeError, ValueError):
            continue


def apply():
    theme = bpy.context.preferences.themes[0]
    ui = theme.user_interface
    for name in ("wcol_regular", "wcol_tool", "wcol_toolbar_item", "wcol_tab", "wcol_text", "wcol_option",
                 "wcol_radio", "wcol_num", "wcol_numslider", "wcol_box", "wcol_scroll", "wcol_progress",
                 "wcol_menu", "wcol_menu_back", "wcol_pulldown", "wcol_tooltip", "wcol_pie_menu",
                 "wcol_menu_item", "wcol_list_item"):
        widget = getattr(ui, name, None)
        if widget is None:
            continue
        field = name in ("wcol_text", "wcol_num", "wcol_numslider", "wcol_menu_back", "wcol_menu", "wcol_tooltip",
                         "wcol_pulldown", "wcol_pie_menu")
        if name not in ("wcol_menu_item", "wcol_list_item"):
            put(widget, "inner", PAPER if field else TABS)
        put(widget, "outline", LINE)
        put(widget, "text", INK)
        put(widget, "text_sel", INK)
        put(widget, "inner_sel", SEL)
        put(widget, "item", MARK)
        try:
            widget.roundness = 0.0
        except (AttributeError, TypeError, ValueError):
            pass
    put(theme.view_3d.space.gradients, "high_gradient", PANEL)
    for space in ("view_3d", "properties", "outliner", "file_browser", "text_editor", "node_editor",
                  "image_editor", "sequence_editor", "dopesheet_editor", "graph_editor", "info", "console",
                  "preferences", "topbar", "statusbar", "nla_editor", "clip_editor", "spreadsheet"):
        area = getattr(getattr(theme, space, None), "space", None)
        if area is None:
            continue
        for key, value in (("header", TABS), ("header_text", INK), ("header_text_hi", INK), ("text", INK),
                           ("text_hi", INK), ("button", TABS), ("button_title", INK), ("button_text", INK),
                           ("button_text_hi", INK), ("navigation_bar", TABS), ("execution_buts", TABS),
                           ("tab_active", PAPER), ("tab_inactive", TABS), ("tab_back", TABS),
                           ("tab_outline", LINE), ("title", INK)):
            put(area, key, value)
        put(area, "back", PAPER if space in ("properties", "outliner", "text_editor", "preferences") else PANEL)
        panels = getattr(area, "panelcolors", None)
        if panels is not None:
            put(panels, "header", TABS)
            put(panels, "back", PAPER)
            put(panels, "sub_back", PANEL)
        editor = getattr(theme, space, None)
        put(editor, "time_scrub_background", TABS)
        put(editor, "grid", LINE)


def quiet_first_start():
    """No splash at Blender's very first start (no preferences saved yet): KLART has set the
    theme. A splash switched on in Blender's preferences shows as usual."""
    import os
    user = bpy.utils.resource_path("USER")
    if not os.path.exists(os.path.join(user, "config", "userpref.blend")):
        bpy.context.preferences.view.show_splash = False


def register():
    try:
        apply()
    except (AttributeError, IndexError, TypeError, ValueError):
        pass  # Another Blender version names things differently: its own theme stays.
    try:
        quiet_first_start()
    except (AttributeError, TypeError, ValueError):
        pass


def unregister():
    pass
'''


def pencil2d(existing, size=(1180, 680)):
    """Pencil2D's settings before its first start: only how large its window is. Its own choice is as
    narrow as its panels, which left a strip of a few pixels to draw on. After that it keeps its own.
    The number is Qt's saveGeometry, version 1.0: a mark, the version, the window with and without its
    frame as left, top, right and bottom, the screen, and neither maximised nor full screen."""
    if existing.strip():
        return existing
    place = (0, 0, size[0] - 1, size[1] - 1)
    raw = struct.pack(">IHH8iiBB", 0x1D9D0CB, 1, 0, *place, *place, 0, 0, 0)
    return "[General]\nWindowGeometry=@ByteArray(" + "".join(f"\\x{byte:x}" for byte in raw) + ")\n"


def files(prefs, tint, config, data, which, blender_versions=(), mozilla=None, thunderbird=None,
          status=DPKG):
    """What KLART writes for the programs that are on this computer:
    (path, make) where make(existing text) returns the new text. config is ~/.config,
    data is ~/.local/share, which(command) tells whether a program is installed, mozilla is
    ~/.mozilla/firefox and thunderbird ~/.thunderbird."""
    dark = bool(prefs["dark"])
    out = []
    if which("firefox-esr") or which("firefox"):
        for profile in firefox_profiles(mozilla or config.parent / ".mozilla/firefox"):
            out += [(profile / "chrome/userChrome.css", lambda old: userchrome(old, tint)),
                    (profile / "user.js", firefox_userjs)]
    if which("thunderbird"):
        for profile in firefox_profiles(thunderbird or config.parent / ".thunderbird"):
            out += [(profile / "chrome/userChrome.css", lambda old: userchrome(old, tint, "thunderbird")),
                    (profile / "user.js", lambda old: firefox_userjs(old, "thunderbird"))]
    if which("foot"):
        out.append((config / "foot/foot.ini", lambda old: foot_ini(old, dark)))
    if which("mpv"):
        out.append((config / "mpv/mpv.conf", lambda old: mpv(old, dark)))
    if which("zathura"):
        out += [(config / "zathura/klart-colors", lambda _old: zathura_colors(dark, tint)),
                (config / "zathura/zathurarc", zathurarc)]
    if which("keepassxc"):
        out.append((config / "keepassxc/keepassxc.ini", keepassxc))
    if which("audacity"):
        version = deb_version("audacity", status)
        out.append((config / "audacity/audacity.cfg", lambda old: audacity(old, dark, version)))
    if which("lmms"):
        out.append((config.parent / ".lmmsrc.xml", lmms))
    if which("obs"):
        out.append((config / "obs-studio/global.ini", obs))
    if which("krita"):
        out += [(data / "krita/color-schemes/KLART.colors", lambda _old: krita_colors(dark, tint)),
                (config / "kritarc", kritarc)]
    if which("gimp"):
        gimp = deb_version("gimp", status)
        out.append((config / "GIMP/3.0/gimprc", lambda old: gimprc(old, dark, gimp)))
    if which("inkscape"):
        out.append((config / "inkscape/preferences.xml", lambda old: inkscape(old, dark)))
    if which("pitivi"):
        out.append((config / "pitivi/pitivi.conf", lambda old: pitivi(old, dark)))
    if which("pencil2d"):
        out.append((config / "Pencil/Pencil.conf", pencil2d))
    if which("mypaint"):
        out.append((config / "mypaint/settings.json", lambda old: mypaint(old, dark)))
    for kind in ("qt5ct", "qt6ct"):
        if which(kind):
            colors, sheet = config / kind / "colors/KLART.conf", config / kind / "qss/KLART.qss"
            out += [(colors, lambda _old: qt_palette(dark, tint)),
                    (sheet, lambda _old: qt_style(dark, tint)),
                    (config / kind / f"{kind}.conf", lambda old, c=colors, k=kind, q=sheet: qtct(old, c, k == "qt6ct", q))]
    if which("godot"):
        version = catalog.GODOT.version
        out.append((config / "godot" / f"editor_settings-{version}.tres", lambda old: godot(old, dark, tint)))
    for version in blender_versions:
        out.append((config / "blender" / version / "scripts/startup/klart_theme.py",
                    lambda _old: blender_startup(dark, tint)))
    return out


def blender_versions(status=DPKG):
    """Blender keeps its settings per version (~/.config/blender/4.3): the installed version from dpkg."""
    found = deb_version("blender", status)
    return [f"{found[0]}.{found[1]}"] if found else []
