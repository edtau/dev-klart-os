"""How long a window takes to open: from the command a shortcut runs to the window on screen.

Runs inside headless Labwc with the desktop started (tests/open.sh). A small window stays in
front, as when a shortcut is pressed while working, so Alt + Tab takes its picture first. Each
command runs seven times; the first is the cold start, the median of the rest the warm one. A
window counts as open when the compositor lists it (wlrctl, foreign toplevel), the moment
Alt + Tab can see it.
Usage: python3 tests/open_bench.py
"""
from statistics import median
import os
import subprocess
import sys
import time

RUNS = 7
LABEL = os.environ.get("OPEN_LABEL", "")
COMMANDS = (("Utforskaren", ["klart", "files"], "se.klart.Workspace"),
            ("Inställningar", ["klart", "settings"], "se.klart.Workspace"),
            ("AI", ["klart", "ai"], "se.klart.Workspace"), ("Anteckningar", ["klart", "notes"], "se.klart.Workspace"),
            ("Terminal", ["klart", "terminal"], "se.klart.Terminal"))
FRONT = """import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk
GLib.set_prgname("klart-bench-front")
window = Gtk.Window(title="Framför")
window.set_default_size(900, 600)
window.add(Gtk.Label(label="Ett program som är framme"))
window.show_all()
Gtk.main()
"""


def toplevels():
    shown = subprocess.run(["wlrctl", "toplevel", "list"], capture_output=True, text=True)
    return [line for line in shown.stdout.splitlines() if line.strip()]


def count(app):
    return sum(1 for line in toplevels() if line.split(":")[0].strip() == app)


def wait(check, seconds, step=.003):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(step)
    return False


def open_once(command, app):
    before = count(app)
    start = time.monotonic()
    proc = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not wait(lambda: count(app) > before, 20):
        proc.kill()
        raise RuntimeError(f"No window from {' '.join(command)}: {toplevels()}")
    ms = (time.monotonic() - start) * 1000
    time.sleep(.4)  # Let it finish drawing before it is closed again.
    subprocess.run(["wlrctl", "toplevel", "close", f"app_id:{app}", "state:active"])
    if not wait(lambda: count(app) <= before, 10, .02):
        raise RuntimeError(f"{app} did not close: {toplevels()}")
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    time.sleep(.5)
    return ms


def fuzzel_once():
    """Super + Space: the launcher builds the list and starts fuzzel. A shim in PATH notes when."""
    stamp = "/tmp/klart-fuzzel-started"
    if os.path.exists(stamp):
        os.unlink(stamp)
    start = time.time()
    proc = subprocess.Popen(["klart", "search"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not wait(lambda: os.path.exists(stamp), 15):
        proc.kill()
        raise RuntimeError("fuzzel did not start")
    with open(stamp) as f:
        at = float(f.read())  # The shim writes it whole (mv), so it is never read half-written.
    time.sleep(.3)
    subprocess.run(["pkill", "-x", "fuzzel"])
    proc.wait(timeout=5)
    time.sleep(.3)
    return (at - start) * 1000


def capture_once():
    """What a shortcut waits for before it starts its program: the picture of the window in front."""
    start = time.monotonic()
    subprocess.run(["busctl", "--user", "--timeout=2", "call", "se.klart.Workspace", "/se/klart/Workspace",
                    "org.gtk.Actions", "Activate", "sava{sv}", "capture", "0", "0"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return (time.monotonic() - start) * 1000


def report(name, times, what=""):
    print(f"OPEN {LABEL} {name} cold {times[0]:.0f} ms, warm median {median(times[1:]):.0f} ms "
          f"(min {min(times[1:]):.0f}, max {max(times[1:]):.0f}){what}", flush=True)


def main():
    front = subprocess.Popen([sys.executable, "-c", FRONT])
    if not wait(lambda: count("klart-bench-front") == 1, 15, .05):
        raise RuntimeError(f"No front window: {toplevels()}")
    time.sleep(1)
    times = [capture_once() for _ in range(RUNS)]
    print(f"OPEN {LABEL} picture of the front window: median {median(times):.0f} ms "
          f"(min {min(times):.0f}, max {max(times):.0f})", flush=True)
    for name, command, app in COMMANDS:
        report(name, [open_once(command, app) for _ in range(RUNS)])
    report("Sök", [fuzzel_once() for _ in range(RUNS)], " to fuzzel")
    front.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
