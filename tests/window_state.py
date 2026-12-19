"""Exit 0 when a window of PROGRAM has STATE (minimized, maximized, active or shown).

Reads the same foreign-toplevel list as the shelf. Used by gui.sh in headless Labwc.
Usage: python3 tests/window_state.py PROGRAM STATE
"""
import sys
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Libxfce4windowing", "0.0")
from gi.repository import Gtk, Libxfce4windowing as Xfw  # noqa: E402

CHECKS = {
    "minimized": lambda w: w.is_minimized(),
    "maximized": lambda w: w.is_maximized() and not w.is_minimized(),
    "active": lambda w: w.is_active(),
    "shown": lambda w: not w.is_minimized(),
}


def main(program, state):
    check = CHECKS[state]
    screen = None
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        screen = screen or Xfw.Screen.get_default()
        if screen is None:
            time.sleep(.1)
            continue
        found = [w for w in screen.get_windows() if program in (w.get_class_ids() or [])]
        if any(check(w) for w in found):
            return 0
        time.sleep(.1)
    seen = [(w.get_class_ids(), w.is_minimized(), w.is_maximized(), w.is_active())
            for w in (screen.get_windows() if screen else [])]
    print(f"No {program} window is {state}. Windows (ids, minimized, maximized, active): {seen}", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
