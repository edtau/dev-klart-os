"""Screen scale from the screen's physical size. No GTK, so the rules can be tested anywhere.

A laptop is read closer than a desktop screen, so built-in panels aim for a denser picture.
Scales come in quarter steps between 100 and 300 %. A screen that reports no size gets 100 %.
"""
import re
from lang import T

STEP = 0.25
LOWEST, HIGHEST = 1.0, 3.0
TARGET_DPI = {True: 110, False: 96}  # Built-in panel, separate screen.
BUILT_IN = re.compile(r"^(eDP|LVDS|DSI)-")
CHOICES = (0, 100, 125, 150, 175, 200, 250, 300)  # 0 means automatic.


def auto_scale(width_px, width_mm, built_in):
    if width_px <= 0 or width_mm <= 0:
        return LOWEST
    dpi = width_px / (width_mm / 25.4)
    if dpi > 600 or dpi < 40:  # Projectors and broken EDID data report nonsense sizes.
        return LOWEST
    scale = round(dpi / TARGET_DPI[built_in] / STEP) * STEP
    return min(HIGHEST, max(LOWEST, scale))


def chosen_scale(output, percent):
    """The scale for one output: the user's choice, or automatic when it is 0."""
    if percent:
        return min(HIGHEST, max(LOWEST, percent / 100))
    return auto_scale(output["width"], output["width_mm"], bool(BUILT_IN.match(output["name"])))


def parse_wlr_randr(text):
    """Outputs from `wlr-randr` text output: name, enabled, current width, physical width, scale."""
    outputs, current = [], None
    for line in text.splitlines():
        if line and not line[0].isspace():
            current = {"name": line.split()[0], "enabled": True, "width": 0, "width_mm": 0, "scale": 1.0}
            outputs.append(current)
            continue
        if current is None:
            continue
        stripped = line.strip()
        size = re.match(r"Physical size: (\d+)x(\d+) mm", stripped)
        mode = re.match(r"(\d+)x(\d+) px.*\bcurrent\b", stripped)
        if size:
            current["width_mm"] = int(size.group(1))
        elif mode:
            current["width"] = int(mode.group(1))
        elif stripped.startswith("Enabled:"):
            current["enabled"] = stripped.split(":", 1)[1].strip() == "yes"
        elif stripped.startswith("Scale:"):
            try:
                current["scale"] = float(stripped.split(":", 1)[1])
            except ValueError:
                pass
    return [o for o in outputs if re.fullmatch(r"[A-Za-z0-9_.-]+", o["name"])]


def commands(outputs, percent):
    """wlr-randr calls that bring every enabled output to its scale. Empty when nothing changes."""
    calls = []
    for output in outputs:
        if not output["enabled"] or not output["width"]:
            continue
        scale = chosen_scale(output, percent)
        if abs(scale - output["scale"]) > 0.01:
            calls.append(["wlr-randr", "--output", output["name"], "--scale", f"{scale:g}"])
    return calls


def label(percent):
    return T("Automatisk") if not percent else f"{percent} %"
