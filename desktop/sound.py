"""Volume and microphone for Inställningar → Ljud, through PipeWire's own wpctl, the tool the
volume keys use too. No GTK here: reading, setting and parsing, so it can be tested anywhere.
Never above 100 %, as the keys."""
import re
import subprocess

SINK, SOURCE = "@DEFAULT_AUDIO_SINK@", "@DEFAULT_AUDIO_SOURCE@"
STEP = 5  # Per cent, as the volume keys.


def parse(text):
    """wpctl get-volume's line, "Volume: 0.45 [MUTED]", as (45, True); None if it is not one."""
    found = re.fullmatch(r"Volume:\s*([0-9]+(?:\.[0-9]+)?)(\s*\[MUTED\])?\s*", text or "")
    if not found:
        return None
    return min(100, max(0, round(float(found.group(1)) * 100))), bool(found.group(2))


def read(device, run=subprocess.run):
    """(per cent, muted) for the default output or input, or None where there is no PipeWire,
    no such device, or no answer within two seconds: then Ljud shows no slider for it."""
    try:
        done = run(["wpctl", "get-volume", device], capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return None
    return parse(done.stdout.strip()) if done.returncode == 0 else None


def playing(run=subprocess.run):
    """Whether a program is playing or recording right now, also through Bluetooth. One that is paused
    is not, and without PipeWire nothing is."""
    try:
        done = run(["wpctl", "status"], capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return False
    return "[active]" in done.stdout


def set_volume(device, percent, run=subprocess.run):
    """The level, 0 to 100 %; -l 1.0 keeps PipeWire from going above 100 % too."""
    level = min(100, max(0, int(percent)))
    return _quietly(run, ["wpctl", "set-volume", "-l", "1.0", device, f"{level / 100:.2f}"])


def set_mute(device, muted, run=subprocess.run):
    return _quietly(run, ["wpctl", "set-mute", device, "1" if muted else "0"])


def _quietly(run, command):
    """True when wpctl took it. A sound server that went away is no reason to stop the window."""
    try:
        return run(command, capture_output=True, timeout=2).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
