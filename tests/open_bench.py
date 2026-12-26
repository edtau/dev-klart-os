"""How long a window takes to open: from the command a shortcut runs to the window on screen.

Runs inside headless Labwc with the desktop started (tests/open.sh). Each command runs seven
times; the first is the cold start, the median of the rest the warm one. A window counts as open
when the compositor lists it (foreign toplevel), the same moment Alt + Tab can see it.
Usage: python3 tests/open_bench.py
"""
from statistics import median
import os
import subprocess
import sys
import time

import faulthandler
import gi
faulthandler.enable()
gi.require_version("Gtk", "3.0")
gi.require_version("Libxfce4windowing", "0.0")
from gi.repository import GLib, Gtk, Libxfce4windowing as Xfw  # noqa: E402

RUNS = 7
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
LABEL = os.environ.get("OPEN_LABEL", "")
COMMANDS = (("Utforskaren", ["klart", "files"]), ("Inställningar", ["klart", "settings"]),
            ("AI", ["klart", "ai"]), ("Anteckningar", ["klart", "notes"]), ("Terminal", ["klart", "terminal"]))


def pump(seconds, until=lambda: False):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and not until():
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if until():
            break
        time.sleep(.002)
    return until()


def open_once(screen, command):
    opened = []
    handler = screen.connect("window-opened", lambda _s, window: opened.append((time.monotonic(), window)))
    start = time.monotonic()
    proc = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shown = pump(20, lambda: bool(opened))
    screen.disconnect(handler)
    if not shown:
        proc.kill()
        raise RuntimeError(f"No window from {' '.join(command)}")
    at, window = opened[0]
    ids = window.get_class_ids() or []
    print("STEP opened", command[1], ids, flush=True)
    pump(.4)  # Let it finish drawing before it is closed again.
    closed = []
    handler = screen.connect("window-closed", lambda _s, w: closed.append(w))
    print("STEP closing", command[1], flush=True)
    window.close(0)
    if not pump(10, lambda: window in closed):
        raise RuntimeError(f"{ids} did not close")
    screen.disconnect(handler)
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    pump(.5)
    return (at - start) * 1000, ids


def fuzzel_once():
    """Super + Space: the launcher builds the list and starts fuzzel. A shim in PATH notes when."""
    stamp = "/tmp/klart-fuzzel-started"
    if os.path.exists(stamp):
        os.unlink(stamp)
    start = time.time()
    proc = subprocess.Popen(["klart", "search"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pump(15, lambda: os.path.exists(stamp))
    with open(stamp) as f:
        at = float(f.read())  # The shim writes it whole (mv), so it is never read half-written.
    pump(.3)
    subprocess.run(["pkill", "-x", "fuzzel"])
    proc.wait(timeout=5)
    return (at - start) * 1000


def capture_once():
    """What a shortcut waits for before it starts its program: the picture of the window in front."""
    start = time.monotonic()
    subprocess.run(["busctl", "--user", "--timeout=2", "call", "se.klart.Workspace", "/se/klart/Workspace",
                    "org.gtk.Actions", "Activate", "sava{sv}", "capture", "0", "0"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return (time.monotonic() - start) * 1000


def main():
    screen = None
    pump(3, lambda: Xfw.Screen.get_default() is not None)
    screen = Xfw.Screen.get_default()
    # A window in front, as when a shortcut is pressed while working: Alt + Tab takes its picture.
    opened = []
    handler = screen.connect("window-opened", lambda _s, window: opened.append(window))
    front = subprocess.Popen([sys.executable, "-c", FRONT], stderr=open("evidence/front.log", "w"))
    pump(10, lambda: bool(opened))
    screen.disconnect(handler)
    pump(1)
    times = [capture_once() for _ in range(RUNS)]
    print(f"OPEN {LABEL} picture of the front window: median {median(times):.0f} ms "
          f"(min {min(times):.0f}, max {max(times):.0f})", flush=True)
    for name, command in COMMANDS:
        times, ids = [], None
        for _ in range(RUNS):
            ms, ids = open_once(screen, command)
            times.append(ms)
        print(f"OPEN {LABEL} {name} cold {times[0]:.0f} ms, warm median {median(times[1:]):.0f} ms "
              f"(min {min(times[1:]):.0f}, max {max(times[1:]):.0f}) app {','.join(ids)}", flush=True)
    times = [fuzzel_once() for _ in range(RUNS)]
    print(f"OPEN {LABEL} Sök cold {times[0]:.0f} ms, warm median {median(times[1:]):.0f} ms "
          f"(min {min(times[1:]):.0f}, max {max(times[1:]):.0f}) to fuzzel", flush=True)
    front.terminate()
    return 0


if __name__ == "__main__":
    GLib.set_prgname("klart-open-bench")
    sys.exit(main())
