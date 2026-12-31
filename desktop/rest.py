"""The computer at rest: locked before it sleeps, and dark and locked when nobody is there.

Before this, a laptop whose lid was opened again showed what was on the screen when it closed, to
whoever opened it. Nothing here runs beside the desktop: it listens, and does nothing in between.

  Rest     what happens when the person leaves, comes back, or the computer is about to sleep
  Wayland  the few words of Wayland it takes to hear that nobody touches the computer
           (ext-idle-notify-v1) and to turn the screens off (wlr-output-power-management-v1). Wayfire
           and Labwc both have them. A film in mpv or Firefox holds the first back by itself.
  Sleep    logind's word that the computer is about to sleep, held back until the screen is locked

What happens later to a laptop that is still dark, on its battery, is in forgotten.py.

No GTK, and no GLib until start(): the rules and the wire format are tested without a screen.
"""
import os
from pathlib import Path
import struct
import sys

MINUTES = (5, 10, 30, 0)  # What Inställningar offers. 0 is never.
# A window in full screen is a game played with a controller or a presentation, which the
# compositor does not see as someone being there. For so many minutes it keeps the screens lit.
FULL_SCREEN = 120
MINUTE = 60  # Seconds. tests/rest_probe.py has shorter ones.


def log(*words):
    print("KLART:", *words, file=sys.stderr, flush=True)


def said(error):
    """What D-Bus says went wrong, without the error's own long name before it."""
    return error.message.rpartition(": ")[2]


class Rest:
    """lock(done) locks and then calls done, also when it could not. screens(lit) turns them on or
    off, busy() is whether a window fills the screen, and later(minutes, call) is a timer."""

    def __init__(self, lock, screens, busy, later):
        self.lock, self.screens, self.busy, self.later = lock, screens, busy, later
        self.turn = 0  # Counts comings and goings, so that a timer from an earlier one does nothing.
        self.away = self.dark = False

    def left(self):
        self.turn += 1
        self.away = True
        self.look(self.turn, 0)

    def look(self, turn, waited):
        if turn != self.turn or not self.away:
            return
        if waited < FULL_SCREEN and self.busy():
            self.later(1, lambda: self.look(turn, waited + 1))
            return
        # Locked first and dark after: never a dark screen that opens to the desktop.
        self.lock(lambda: self.darken(turn))

    def darken(self, turn):
        if turn == self.turn and self.away:
            self.dark = True
            self.screens(False)

    def back(self):
        self.turn += 1
        self.away = False
        if self.dark:
            self.dark = False
            self.screens(True)


def u32(value):
    return struct.pack("=I", value)


def text(value):
    data = value.encode() + b"\0"
    return u32(len(data)) + data + b"\0" * (-len(data) % 4)


class Wayland:
    """send(bytes) writes to the compositor and feed(bytes) takes what it answers. left() and back()
    are called when nobody has touched the computer for the chosen minutes, and when someone does."""

    DISPLAY, REGISTRY, READY = 1, 2, 3
    WANTED = {"wl_seat": "seat", "ext_idle_notifier_v1": "notifier", "zwlr_output_power_manager_v1": "power"}

    def __init__(self, send, left, back):
        self.send, self.left, self.back = send, left, back
        self.seat = self.notifier = self.power = self.notice = self.minutes = 0
        self.outputs, self.switches = {}, {}  # A screen's name in the registry: its object, its switch.
        self.ready, self.error, self.data = False, "", b""
        self.last = self.READY
        self.request(self.DISPLAY, 1, u32(self.REGISTRY))  # wl_display.get_registry
        self.request(self.DISPLAY, 0, u32(self.READY))  # wl_display.sync: everything is listed.

    def new(self):
        self.last += 1  # Wayland wants the next free number, and none is used again here.
        return self.last

    def request(self, target, opcode, body=b""):
        self.send(struct.pack("=II", target, (8 + len(body)) << 16 | opcode) + body)

    def bind(self, name, interface):
        number = self.new()
        self.request(self.REGISTRY, 0, u32(name) + text(interface) + u32(1) + u32(number))
        return number

    # ------------------------------------------------------------ what KLART asks for
    def watch(self, minutes):
        """Say when nobody has touched the computer for so long. 0: do not."""
        self.minutes = minutes
        if not self.ready or not self.notifier or not self.seat:
            return
        if self.notice:
            self.request(self.notice, 0)  # destroy
            self.notice = 0
        if minutes:
            self.notice = self.new()
            self.request(self.notifier, 1, u32(self.notice) + u32(int(minutes * 60000)) + u32(self.seat))

    def screens(self, lit):
        for switch in self.switches.values():
            self.request(switch, 0, u32(int(lit)))

    def switch(self, name):
        self.switches[name] = self.new()
        self.request(self.power, 0, u32(self.switches[name]) + u32(self.outputs[name]))

    # ------------------------------------------------------------ what the compositor says
    def feed(self, data):
        self.data += data
        while len(self.data) >= 8:
            target, word = struct.unpack_from("=II", self.data)
            size, opcode = word >> 16, word & 0xffff
            if size < 8:
                raise ValueError("the compositor's answer cannot be read")
            if len(self.data) < size:
                return
            body, self.data = self.data[8:size], self.data[size:]
            self.event(target, opcode, body)

    def event(self, target, opcode, body):
        if target == self.REGISTRY:
            name = struct.unpack_from("=I", body)[0]
            if opcode == 0:
                length = struct.unpack_from("=I", body, 4)[0]
                self.appeared(name, body[8:8 + length - 1].decode())
            elif opcode == 1:
                self.outputs.pop(name, None)
                self.gone(self.switches.pop(name, 0))
        elif target == self.READY and opcode == 0:
            self.ready = True
            for name in self.outputs if self.power else ():
                self.switch(name)
            self.screens(True)  # If the desktop stopped while they were dark, nobody else lights them.
            self.watch(self.minutes)
        elif target == self.notice and self.notice:
            (self.left, self.back)[opcode]()
        elif target in self.switches.values() and opcode == 1:  # failed: the screen has no such switch.
            name = next(name for name, switch in self.switches.items() if switch == target)
            self.gone(self.switches.pop(name))
        elif target == self.DISPLAY and opcode == 0:
            length = struct.unpack_from("=I", body, 8)[0]
            self.error = body[12:12 + length - 1].decode(errors="replace")

    def appeared(self, name, interface):
        if interface == "wl_output":
            self.outputs[name] = self.bind(name, interface)
            if self.ready and self.power:
                self.switch(name)
        elif interface in self.WANTED and not getattr(self, self.WANTED[interface]):
            setattr(self, self.WANTED[interface], self.bind(name, interface))

    def gone(self, switch):
        if switch:
            self.request(switch, 1)  # destroy

    def missing(self):
        return [name for name, field in self.WANTED.items() if not getattr(self, field)]


def locked(proc=Path("/proc"), user=None):
    """Whether the person's swaylock is there already: Super + L, or KLART before. One that has ended
    but still stands in the list (Z) is not."""
    user = os.getuid() if user is None else user
    for stat in proc.glob("[0-9]*/stat"):
        try:
            name, _, rest_of_it = stat.read_text(errors="replace").partition("(")[2].rpartition(")")
            if name == "swaylock" and rest_of_it.split()[0] not in "ZX" and stat.stat().st_uid == user:
                return True
        except (OSError, IndexError):
            continue
    return False


LOGIN, MANAGER, PATH = "org.freedesktop.login1", "org.freedesktop.login1.Manager", "/org/freedesktop/login1"


class Sleep:
    """before(done) is called when the computer is about to sleep, and it waits until done (logind
    gives it five seconds). after() is called when it has woken."""

    def __init__(self, before, after, glib, gio):
        self.before, self.after, self.glib, self.gio = before, after, glib, gio
        self.bus, self.hold = None, -1
        gio.bus_get(gio.BusType.SYSTEM, None, self.connected)

    def connected(self, _source, result):
        try:
            self.bus = self.gio.bus_get_finish(result)
        except self.glib.Error as err:
            log("the screen is not locked before sleep:", said(err))
            return
        self.bus.signal_subscribe(LOGIN, MANAGER, "PrepareForSleep", PATH, None, self.gio.DBusSignalFlags.NONE,
                                  lambda *signal: self.sleeps(signal[5].unpack()[0]))
        self.take()

    def take(self):
        why = self.glib.Variant("(ssss)", ("sleep", "KLART", "Låser skärmen", "delay"))
        self.bus.call_with_unix_fd_list(LOGIN, PATH, MANAGER, "Inhibit", why, self.glib.VariantType("(h)"),
                                        self.gio.DBusCallFlags.NONE, -1, None, None, self.taken)

    def taken(self, bus, result):
        try:
            answer, descriptors = bus.call_with_unix_fd_list_finish(result)
            self.release()
            self.hold = descriptors.get(answer.unpack()[0])
        except self.glib.Error as err:
            log("the computer does not wait for the lock before sleep:", said(err))

    def release(self):
        if self.hold >= 0:
            os.close(self.hold)
            self.hold = -1

    def sleeps(self, soon):
        if soon:
            self.before(self.release)
        else:
            self.after()
            self.take()


class Keeper:
    """The three together, in the desktop's process."""

    def __init__(self, forget, busy, minutes, live=False):
        from gi.repository import Gio, GLib
        self.glib, self.gio, self.forget, self.live = GLib, Gio, forget, live
        self.socket = self.wayland = self.forgotten = None

        def later(minutes, call):
            GLib.timeout_add_seconds(minutes * MINUTE, lambda: call() and False)
        self.rest = Rest(self.lock, self.screens, busy, later)
        import battery
        if battery.read() is not None and not live:
            import forgotten
            work = forgotten.Work(os.cpu_count() or 1)
            self.forgotten = forgotten.Forgotten(work.calm, self.doze, later)
        try:
            self.connect(minutes)
        except (OSError, KeyError) as err:
            log("the screens stay lit when nobody is there:", err)
        self.sleep = Sleep(self.lock, self.woken, GLib, Gio)

    def doze(self):
        log("left on its battery: the computer goes to sleep")
        try:
            self.gio.Subprocess.new(["systemctl", "suspend"], self.gio.SubprocessFlags.NONE).wait_async(None, None)
        except self.glib.Error as err:
            log("it cannot sleep:", err.message)

    def woken(self):
        """Lit again, and the minutes are counted from now: a computer that something else than a
        person woke goes dark again, instead of shining until the battery is empty."""
        self.rest.back()
        if self.wayland:
            self.watch(self.wayland.minutes)

    def lock(self, done):
        """swaylock in KLART's colours, up before done is called: -f returns when the screen is
        locked."""
        if self.live or locked():  # The live system has no password to open it with.
            done()
            return
        import palette
        self.forget()  # Window pictures never outlive an unlocked session.
        try:
            process = self.gio.Subprocess.new(["swaylock", "-f", *palette.swaylock_args()],
                                              self.gio.SubprocessFlags.NONE)
        except self.glib.Error as err:
            log("the screen cannot be locked:", err.message)
            done()
            return
        process.wait_async(None, lambda *_: done())

    # ------------------------------------------------------------ the compositor
    def connect(self, minutes):
        import socket  # Only the desktop connects; the other programs read MINUTES.
        place = Path(os.environ.get("XDG_RUNTIME_DIR", "/")) / os.environ["WAYLAND_DISPLAY"]
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        self.socket.connect(str(place))
        self.wayland = Wayland(self.socket.sendall, self.rest.left, self.rest.back)
        self.wayland.watch(minutes)
        self.glib.io_add_watch(self.socket.fileno(), self.glib.PRIORITY_DEFAULT,
                               self.glib.IO_IN | self.glib.IO_HUP | self.glib.IO_ERR, self.read)

    def read(self, _descriptor, _condition):
        if not self.wayland:
            return False
        try:
            data = self.socket.recv(65536)
            self.wayland.feed(data)
        except (OSError, ValueError) as err:
            data = b""
            log("the compositor is not heard any more:", err)
        if data and not self.wayland.error:
            return True
        if self.wayland.error:
            log("the compositor:", self.wayland.error)
        self.socket.close()
        self.socket = self.wayland = None
        return False

    def watch(self, minutes):
        self.tell(lambda: self.wayland.watch(minutes))

    def screens(self, lit):
        self.tell(lambda: self.wayland.screens(lit))
        if self.forgotten:
            self.forgotten.dark(not lit)

    def tell(self, call):
        if self.wayland:
            try:
                call()
            except OSError as err:  # The session is ending.
                log("the compositor is gone:", err)
