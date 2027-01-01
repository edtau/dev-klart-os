"""KLART's Wayfire configuration: the same keys as Labwc, KLART's title bars, frosted glass.

Wayfire draws the blur behind KLART's own windows, search and the window switcher. Everything
else stays opaque and costs nothing. Without usable graphics the session falls back to Labwc
(klart-session), and KLART's windows are then opaque (widgets.glass_active).

Run as a program it writes the file the session starts Wayfire with:
    python3 wayfire.py --write ~/.config/klart/wayfire.ini
"""
from pathlib import Path
import sys

import palette

BUS = "busctl --user call se.klart.Workspace /se/klart/Workspace org.gtk.Actions Activate sava{sv}"

# Same keys as /etc/xdg/labwc/rc.xml. Alt + Shift + Tab sends 0: busctl reads -1 as an option.
def straight(page, reserve=None):
    """One of the desktop's own windows, asked for as Alt + Tab is: starting Python on the way took as
    long again as opening Sök. Without a desktop that answers, klart opens it, so the key always works."""
    return f"sh -c '{BUS.replace('call', '--timeout=2 call')} open 1 as 1 {page} 0 || {reserve or f'klart {page}'}'"


SEARCH = straight("search", "KLART_RESERV=1 klart search")  # A simpler search in reserve.
COMMANDS = [
    ("search", "<super> KEY_SPACE", SEARCH),
    ("terminal", "<super> KEY_T", straight("terminal")),
    ("notes", "<super> KEY_N", straight("notes")),
    ("ai", "<super> KEY_A", straight("ai")),
    ("files", "<super> KEY_E", straight("files")),
    ("scratch", "<super> KEY_S", "klart scratch"),
    ("settings", "<super> KEY_I", straight("settings")),
    ("lock", "<super> KEY_L", "klart lock"),
    ("shortcuts", "<super> KEY_F1", straight("keys")),
    ("menu", "<super> KEY_ESC", straight("meny")),
    ("switch", "<alt> KEY_TAB", f"{BUS} switch 1 i 1 0"),
    ("switch_back", "<alt> <shift> KEY_TAB", f"{BUS} switch 1 i 0 0"),
] + [(f"window{n}", f"<super> KEY_{n}", f"{BUS} window 1 i {n} 0") for n in range(1, 10)]
# Undan (aside.py), when it is chosen: the keys that otherwise put a window on half the screen.
ASIDE = [(name, f"<super> {shift}KEY_{key}", f"{BUS} aside 1 i {number} 0") for name, shift, key, number in (
    ("aside_left", "", "LEFT", 0), ("aside_right", "", "RIGHT", 1),
    ("beside_left", "<shift> ", "LEFT", 2), ("beside_right", "<shift> ", "RIGHT", 3))]
# The laptop's own keys: volume through PipeWire (wpctl, never above 100 %), the microphone, and
# the screen's brightness through brightnessctl, which logind lets the person at the computer set
# (never all the way to black). Labwc binds the same (rc.xml, tests/test_shortcuts.py).
def shown(command, what):
    """The key's command, and then a word to the desktop to show the new level (level.py)."""
    return f"sh -c '{command}; {BUS.replace('call', '--timeout=2 call')} level 1 s {what} 0'"


MEDIA = [
    ("volume_up", "KEY_VOLUMEUP", shown("wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+", "volume")),
    ("volume_down", "KEY_VOLUMEDOWN", shown("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-", "volume")),
    ("mute", "KEY_MUTE", shown("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle", "volume")),
    ("mic_mute", "KEY_MICMUTE", shown("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle", "mic")),
    ("brightness_up", "KEY_BRIGHTNESSUP", shown("brightnessctl set 5%+", "light")),
    ("brightness_down", "KEY_BRIGHTNESSDOWN", shown("brightnessctl -n set 5%-", "light")),
]

# ipc and ipc-rules: the desktop asks where windows stand and puts them back (compositor.py). Only the
# person's own programs reach the socket.
PLUGINS = ("autostart blur command decoration foreign-toplevel grid gtk-shell ipc ipc-rules move place resize "
           "session-lock shortcuts-inhibit window-rules wm-actions xdg-activation")

# Blur only where KLART draws glass: its own windows, search and the switcher. Other programs
# are opaque, so blurring behind them would cost time and show nothing.
# No full stop in a name: Wayfire takes it for a number, throws the whole rule away and blurs around
# every program (tests/logout.sh reads its log). So klart, not se.klart, and the background has
# another name.
GLASS_VIEWS = ('app_id contains "klart" | app_id contains "edtau" | app_id is "fuzzel" | '
               'app_id is "launcher" | title is "fuzzel"')


def wayfire_color(hex_colour, alpha):
    """A colour as Wayfire's four numbers, "r g b a" from 0 to 1. Never #rrggbb: Wayfire's config
    reads # as the start of a comment, so the colour was thrown away and X11 programs such as
    VSCodium got Wayfire's own title bar colours."""
    red, green, blue = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return " ".join(f"{value:.4f}" for value in (red, green, blue, alpha))


def title_colors(dark, tint, glass):
    """Active and inactive title bar colours: part of the window, lightly frosted."""
    c = palette.tinted(dark, tint)
    alpha = 0xb0 / 255 if glass else 1.0
    return wayfire_color(c["tabs"], alpha), wayfire_color(c["tabs"], alpha)


def pad(values):
    """The choices for the touchpad, from the preferences: (scroll as on a phone, tap to click)."""
    return values.get("pad_natural", False), values.get("pad_tap", True)


def config(dark=False, tint=None, glass=True, layout="se", touchpad=(False, True), aside=False):
    active, inactive = title_colors(dark, tint, glass)
    lines = [
        "# KLART: generated by /usr/share/klart/wayfire.py. Changed by Inställningar, not by hand.",
        "[core]",
        f"plugins = {PLUGINS}",
        # GTK programs draw their own title bars (headerbar in klart.css); Wayfire only frames
        # X11 programs, with a small title in KLART's colours.
        "preferred_decoration_mode = client",
        "close_top_view = <alt> KEY_F4",
        "vwidth = 1",
        "vheight = 1",
        # X11 programs (VSCodium, some games) still work: Xwayland starts when the first one
        # connects. Until then its 86 MiB stay free, measured on an AMD FX 8350.
        "xwayland = lazy",
        "",
        "[input]",
        f"xkb_layout = {layout}",
        # Wayfire's own default lets the palm move the pointer, and the text cursor with it, in the
        # middle of a sentence. The touchpad rests while the keyboard is in use, always.
        "disable_touchpad_while_typing = true",
        f"natural_scroll = {str(touchpad[0]).lower()}",
        f"tap_to_click = {str(touchpad[1]).lower()}",
        "",
        "[autostart]",
        "autostart_wf_shell = false",
        "klart = sh /etc/xdg/labwc/autostart",
        "",
        "[decoration]",
        "font = Inter",
        "title_height = 22",
        "border_size = 1",
        "button_order = minimize maximize close",  # KLART LUFT 2.0: monochrome, on the right.
        f"active_color = {active}",
        f"inactive_color = {inactive}",
        "",
        "[blur]",
        "method = kawase",
        # Softer and cheaper glass (KLART LUFT, next level): two passes at a small offset. The
        # windows are opaque enough (palette.GLASS) that what lies behind only tints them.
        "kawase_iterations = 2",
        "kawase_offset = 1.2",
        "kawase_degrade = 2",
        "saturation = 1.1",
        f"blur_by_default = {GLASS_VIEWS if glass else 'none'}",
        "",
        "[command]",
    ]
    for name, key, command in COMMANDS + (ASIDE if aside else []):
        lines += [f"binding_{name} = {key}", f"command_{name} = {command}"]
    for name, key, command in MEDIA:  # Held down, the volume and the light keep changing.
        lines += [f"repeatable_binding_{name} = {key}", f"command_{name} = {command}"]
    lines += [
        "",
        "[wm-actions]",
        "toggle_fullscreen = <super> KEY_F",
        "minimize = <super> KEY_M",
        "",
        "[grid]",
        *(() if aside else ("slot_l = <super> KEY_LEFT", "slot_r = <super> KEY_RIGHT")),
        "slot_c = <super> KEY_UP",
        "restore = <super> KEY_DOWN",
        "duration = 150ms",
        "",
        "[move]",
        "activate = <super> BTN_LEFT",
        "",
        "[resize]",
        "activate = <super> BTN_RIGHT",
        "",
        # A new window opens in the middle of the screen, as a sheet on a calm desk: the welcome,
        # a game's message and Snabbvisning no longer start in a corner. Labwc does the same.
        "[place]",
        "mode = center",
        "",
    ]
    return "\n".join(lines)


def keyboard(default="/etc/default/keyboard"):
    """The layout chosen at installation (Debian's file), Swedish otherwise."""
    try:
        for line in Path(default).read_text().splitlines():
            if line.startswith("XKBLAYOUT="):
                value = line.split("=", 1)[1].strip().strip('"').split(",")[0]
                if value.replace("_", "").isalnum():
                    return value
    except OSError:
        pass
    return "se"


def write(path, dark, tint, glass, touchpad=(False, True), aside=False):
    """Write the file only when it changes: Wayfire rereads it on every change. The screens kept
    in Inställningar → Bildskärm (skarmar.json beside it) go in as Wayfire's own output sections."""
    import screens
    path = Path(path)
    text = config(dark, tint, glass, keyboard(), touchpad, aside)
    outputs = screens.wayfire_sections(screens.placed(path.parent / screens.FILE))
    if outputs:
        text = text.rstrip("\n") + "\n\n" + "\n".join(outputs)
    try:
        if path.read_text() == text:
            return False
    except OSError:
        pass
    from model import write_atomic
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, text)
    return True


def main(argv):
    if len(argv) == 3 and argv[1] == "--write":
        from model import Preferences
        import xdg
        values = Preferences(xdg.preferences()).values
        palette.choose(values.get("theme", ""))
        try:
            tint = (xdg.cache() / "klart/tint").read_text().strip() or None
        except OSError:
            tint = None
        write(argv[2], values.get("dark", False), tint if values.get("tint", True) else None,
              values.get("glass", True), pad(values), values.get("aside", False))
        return 0
    print(config())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
