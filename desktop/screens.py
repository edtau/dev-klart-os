"""Inställningar → Bildskärm: resolution, scale, placement and which screens are on, through
wlr-randr, which Wayfire and Labwc both answer. No GTK here, so it can be tested anywhere. It
replaces wdisplays for the common case.

What the person chose is kept in ~/.config/klart/skarmar.json: under "screens" one entry per
connector (eDP-1, HDMI-A-1) with its mode, its scale in per cent (0: KLART's automatic, display.py),
where it is beside the first screen, and whether it is on; under "placed" where that put every
screen when it was kept. The desktop applies the choice with wlr-randr when it starts and when a
screen is connected, in both window managers; Wayfire also gets "placed" as [output:…] sections in
its own file (wayfire.py), written before Wayfire runs, so neither its start nor a reread of the
file undoes it.
"""
from dataclasses import dataclass
import json
from pathlib import Path
import re

import display

FILE = "skarmar.json"
PLACES = ("right", "left", "above", "below")
CONFIRM = 15  # Seconds before a new resolution or placement goes back by itself, unless kept.
NAME = re.compile(r"[A-Za-z0-9_.-]{1,64}")
MODE = re.compile(r"(\d{2,5})x(\d{2,5})@([0-9]{1,3}(?:\.[0-9]{1,6})?)")


@dataclass(frozen=True)
class Plan:
    """One screen as it should be: wlr-randr's words, and Wayfire's."""
    name: str
    enabled: bool
    mode: str  # 1920x1080@60.000000, or "" to leave it as it is.
    x: int
    y: int
    scale: float


def path(config):
    return Path(config) / "klart" / FILE


def _read(file):
    try:
        raw = json.loads(Path(file).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def load(config):
    """The chosen layout, every value checked: a hand-edited or broken file gives nothing."""
    raw = _read(path(config)).get("screens")
    layout = {}
    for name, value in (raw.items() if isinstance(raw, dict) else ()):
        if not NAME.fullmatch(str(name)) or not isinstance(value, dict):
            continue
        entry = {}
        if isinstance(value.get("mode"), str) and MODE.fullmatch(value["mode"]):
            entry["mode"] = value["mode"]
        if value.get("scale") in display.CHOICES:
            entry["scale"] = value["scale"]
        if value.get("place") in PLACES:
            entry["place"] = value["place"]
        if isinstance(value.get("enabled"), bool):
            entry["enabled"] = value["enabled"]
        layout[name] = entry
    return layout


def placed(file):
    """The plans kept with the layout, for Wayfire's file: from the file alone, before Wayfire runs."""
    plans = []
    for item in _read(file).get("placed") or ():
        try:
            plan = Plan(str(item["name"]), bool(item["enabled"]), str(item["mode"]), int(item["x"]),
                        int(item["y"]), float(item["scale"]))
        except (KeyError, TypeError, ValueError):
            continue
        if NAME.fullmatch(plan.name) and (not plan.mode or MODE.fullmatch(plan.mode)) and 1 <= plan.scale <= 3:
            plans.append(plan)
    return plans


def save(config, layout, plans):
    from model import write_atomic
    target = path(config)
    target.parent.mkdir(parents=True, exist_ok=True)
    keep = {"screens": layout, "placed": [plan.__dict__ for plan in plans]}
    write_atomic(target, json.dumps(keep, indent=1, sort_keys=True) + "\n")


def mode_text(width, height, refresh):
    return f"{width}x{height}@{refresh}"


def current_mode(output):
    for width, height, refresh, _preferred, now in output["modes"]:
        if now:
            return mode_text(width, height, refresh)
    return ""


def choices(output):
    """The modes worth offering, largest first: one per size, its highest refresh rate."""
    best = {}
    for width, height, refresh, preferred, _now in output["modes"]:
        key = (width, height)
        if key not in best or float(refresh) > float(best[key][0]):
            best[key] = (refresh, preferred)
    return [(mode_text(w, h, best[(w, h)][0]), w, h, float(best[(w, h)][0]), best[(w, h)][1])
            for w, h in sorted(best, key=lambda size: (-size[0] * size[1], -size[0]))]


def first(outputs):
    """The screen the others are placed beside: the built-in one, else the first listed."""
    for output in outputs:
        if display.BUILT_IN.match(output["name"]):
            return output
    return outputs[0] if outputs else None


def arrange(outputs, layout, percent):
    """Every screen as it should be. Positions follow from the sizes: the first screen at 0,0,
    the others beside it in their direction, one after another, in logical pixels."""
    base = first(outputs)
    if base is None:
        return []
    sizes, wanted = {}, {}
    for output in outputs:
        chosen = layout.get(output["name"], {})
        on = chosen.get("enabled", output["enabled"]) or output is base  # Never every screen off.
        mode = chosen.get("mode") if chosen.get("mode") in [c[0] for c in choices(output)] else ""
        found = MODE.fullmatch(mode or current_mode(output))
        width, height = (int(found[1]), int(found[2])) if found else (output["width"], output["height"])
        own = chosen.get("scale", percent)
        scale = display.chosen_scale({**output, "width": width}, own)
        sizes[output["name"]] = (round(width / scale), round(height / scale))
        wanted[output["name"]] = (on, mode, scale)
    reach = {"right": sizes[base["name"]][0], "left": 0, "below": sizes[base["name"]][1], "above": 0}
    spots = {base["name"]: (0, 0)}
    for output in outputs:
        name = output["name"]
        if output is base or not wanted[name][0]:
            continue
        place = layout.get(name, {}).get("place", "right")
        wide, tall = sizes[name]
        if place == "right":
            spots[name] = (reach["right"], 0)
            reach["right"] += wide
        elif place == "left":
            reach["left"] -= wide
            spots[name] = (reach["left"], 0)
        elif place == "below":
            spots[name] = (0, reach["below"])
            reach["below"] += tall
        else:
            reach["above"] -= tall
            spots[name] = (0, reach["above"])
    left = min(x for x, _y in spots.values())
    top = min(y for _x, y in spots.values())
    plans = []
    for output in outputs:
        on, mode, scale = wanted[output["name"]]
        x, y = spots.get(output["name"], (0, 0))
        plans.append(Plan(output["name"], on, mode, x - left, y - top, scale))
    return plans


def commands(plans, outputs):
    """wlr-randr calls that bring every screen to its plan; empty when nothing changes. A screen
    is turned off last and on first, so there is always one to show the desktop."""
    now = {o["name"]: o for o in outputs}
    calls = []
    for plan in sorted(plans, key=lambda p: not p.enabled):
        output = now.get(plan.name)
        if output is None:
            continue
        if not plan.enabled:
            if output["enabled"]:
                calls.append(["wlr-randr", "--output", plan.name, "--off"])
            continue
        call = ["wlr-randr", "--output", plan.name]
        if not output["enabled"]:
            call.append("--on")
        if plan.mode and plan.mode != current_mode(output):
            call += ["--mode", plan.mode + "Hz"]
        if (plan.x, plan.y) != (output["x"], output["y"]):
            call += ["--pos", f"{plan.x},{plan.y}"]
        if abs(plan.scale - output["scale"]) > 0.01:
            call += ["--scale", f"{plan.scale:g}"]
        if len(call) > 3:
            calls.append(call)
    return calls


def wayfire_sections(plans):
    """[output:NAME] for Wayfire's file. Its mode wants the refresh rate in millihertz."""
    lines = []
    for plan in plans:
        lines.append(f"[output:{plan.name}]")
        if not plan.enabled:
            lines.append("mode = off")
        else:
            found = MODE.fullmatch(plan.mode) if plan.mode else None
            if found:
                lines.append(f"mode = {found[1]}x{found[2]}@{round(float(found[3]) * 1000)}")
            lines.append(f"position = {plan.x},{plan.y}")
            lines.append(f"scale = {plan.scale:g}")
        lines.append("")
    return lines


def chosen(config, outputs, percent):
    """The plans for what is connected now, from the file; [] when nothing was chosen here."""
    layout = load(config)
    if not layout or not outputs:
        return []
    return arrange(outputs, layout, percent)
