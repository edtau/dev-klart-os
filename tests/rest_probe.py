"""Locked before sleep, dark and locked when nobody is there, with a real compositor and swaylock.

Run in a session of its own with a bus of its own: tests/gui.sh (Labwc) and wayfire-probe.yml
(Wayfire). logind is played by this file, on that bus, since a container has none: it hands out the
delay, says that the computer is about to sleep, and hears when KLART lets go."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../desktop"))
os.environ["DBUS_SYSTEM_BUS_ADDRESS"] = os.environ["DBUS_SESSION_BUS_ADDRESS"]
import gi  # noqa: E402
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402
import palette  # noqa: E402
import rest  # noqa: E402

XML = """<node><interface name="org.freedesktop.login1.Manager">
<method name="Inhibit"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="s" direction="in"/><arg type="h" direction="out"/></method>
<signal name="PrepareForSleep"><arg type="b"/></signal></interface></node>"""
SECRET = (255, 0, 160)


def turn():
    while GLib.MainContext.default().iteration(False):
        pass
    time.sleep(0.01)


def wait(ready, why, seconds=10):
    end = time.monotonic() + seconds
    while not ready():
        assert time.monotonic() < end, why
        turn()


def pause(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        turn()


class Logind:
    def __init__(self):
        self.pipes = []
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        self.bus.register_object(rest.PATH, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], self.called, None, None)
        Gio.bus_own_name_on_connection(self.bus, rest.LOGIN, Gio.BusNameOwnerFlags.NONE, None, None)

    def called(self, _bus, _sender, _path, _interface, _method, asked, invocation):
        assert asked.unpack()[0] == "sleep" and asked.unpack()[3] == "delay", asked.unpack()
        read, write = os.pipe()
        os.set_blocking(read, False)
        self.pipes.append(read)
        handed = Gio.UnixFDList.new_from_array([write])
        invocation.return_value_with_unix_fd_list(GLib.Variant("(h)", (0,)), handed)

    def held(self):
        try:
            return os.read(self.pipes[-1], 1) != b""
        except BlockingIOError:
            return True

    def sleep(self, soon):
        self.bus.emit_signal(None, rest.PATH, rest.MANAGER, "PrepareForSleep", GLib.Variant("(b)", (soon,)))


def shown():
    """The colour in the corner of the screen, or None when it is dark and there is no picture."""
    done = subprocess.run(["grim", "-t", "ppm", "-g", "20,20 4x4", "-"], capture_output=True, timeout=10)
    return tuple(done.stdout[-3:]) if done.returncode == 0 and done.stdout else None


def near(one, other):
    return one is not None and all(abs(a - b) < 12 for a, b in zip(one, other))


def locked():
    return subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "swaylock"], stdout=subprocess.DEVNULL).returncode == 0


def unlock():
    subprocess.run(["pkill", "-USR1", "-u", str(os.getuid()), "-x", "swaylock"], check=True)
    wait(lambda: not locked(), "swaylock did not let go")
    pause(0.5)


def main():
    window = Gtk.Window(title="Hemligt")
    css = Gtk.CssProvider()
    css.load_from_data(b"window { background: rgb(%d,%d,%d); }" % SECRET)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 800)
    window.set_decorated(False)
    window.fullscreen()
    window.show_all()
    wait(lambda: near(shown(), SECRET), "the window is not on the screen")
    paper = tuple(bytes.fromhex(palette.DARK["paper"].lstrip("#")))

    logind, forgot, busy, modes = Logind(), [], [False], []
    keeper = rest.Keeper(lambda: forgot.append(1), lambda: busy[0], 0)
    wire, heard = keeper.wayland, keeper.wayland.event

    def event(target, opcode, body):  # What the compositor says of the screens themselves.
        if target in wire.switches.values() and opcode == 0:
            modes.append(int.from_bytes(body, sys.byteorder))
        heard(target, opcode, body)
    wire.event = event
    wait(lambda: wire.ready and logind.pipes, "the compositor or logind did not answer")
    assert not wire.missing(), wire.missing()
    pause(0.3)

    # ---- The lid is closed.
    assert logind.held()
    began = time.monotonic()
    logind.sleep(True)
    wait(lambda: not logind.held(), "KLART never let the computer sleep")
    took = time.monotonic() - began
    assert locked() and forgot, "the computer slept unlocked"
    colour = shown()
    assert near(colour, paper), f"the screen shows {colour} when the computer sleeps, not the lock"
    assert took < 4, f"{took:.1f} s: logind waits no more than five"
    logind.sleep(False)
    wait(logind.held, "nothing holds the next sleep back")
    assert locked(), "waking up opened the computer"
    # Asleep again while it is locked: the second swaylock gives up, and the first one stays.
    logind.sleep(True)
    wait(lambda: not logind.held(), "a locked computer cannot sleep")
    assert locked() and near(shown(), paper)
    logind.sleep(False)
    wait(logind.held, "nothing holds the third sleep back")
    unlock()
    assert near(shown(), SECRET)
    print(f"PASS locked before sleep, {took * 1000:.0f} ms")

    # ---- Nobody is there.
    del modes[:]
    keeper.watch(0.02)  # 1.2 seconds
    wait(lambda: modes[-1:] == [0], "the screen never went dark")
    assert locked(), "dark, but not locked"
    subprocess.run(["wlrctl", "pointer", "move", "15", "15"], check=True)
    wait(lambda: modes[-1:] == [1], "the pointer does not light the screen")
    keeper.watch(0)
    pause(0.5)
    assert locked() and near(shown(), paper), f"back to {shown()}, not to the lock"
    unlock()
    assert near(shown(), SECRET)
    print("PASS dark and locked when nobody is there, lit by the pointer")

    # ---- A game in full screen, and never.
    del modes[:]
    busy[0] = True
    keeper.watch(0.02)
    pause(2.5)
    assert not locked() and not modes, "a game was locked"
    subprocess.run(["wlrctl", "pointer", "move", "15", "15"], check=True)
    busy[0] = False
    keeper.watch(0)
    pause(2.5)
    assert not locked() and not modes, "locked although the choice is never"
    print("PASS a window in full screen, and never")

    # ---- The desktop stops while the screen is dark, and klart-vakt starts it again.
    keeper.watch(0.02)
    wait(lambda: modes[-1:] == [0], "the screen never went dark again")
    keeper.socket.shutdown(socket.SHUT_RDWR)  # As when a program ends. Only one at a time may turn screens off.
    wait(lambda: keeper.wayland is None, "the first one is still there")
    again = rest.Keeper(lambda: None, lambda: False, 0)
    wait(lambda: again.wayland.ready, "no answer the second time")
    wait(lambda: near(shown(), paper), "the screen stayed dark when the desktop came back")
    assert locked()
    unlock()
    print("PASS lit again after a restart, and still locked")
    Path("evidence").is_dir() and subprocess.run(["grim", "evidence/efter-vila.png"], check=False)


main()
