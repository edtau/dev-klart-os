"""Locked before the computer sleeps, dark and locked when nobody is there (desktop/rest.py)."""
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import rest  # noqa: E402


class Room:
    """What Rest does to the world, as one list in order, and a clock that is wound by hand."""

    def __init__(self, busy=lambda: False, slow=False):
        self.done, self.timers, self.waiting, self.slow = [], [], [], slow
        self.rest = rest.Rest(self.lock, lambda lit: self.done.append("tänd" if lit else "släck"), busy,
                              lambda minutes, call: self.timers.append((minutes, call)))

    def lock(self, done):
        self.done.append("lås")
        self.waiting.append(done)
        if not self.slow:
            self.waiting.pop()()

    def minute(self):
        timers, self.timers = self.timers, []
        for minutes, call in timers:
            assert minutes == 1
            call()


class Rules(unittest.TestCase):
    def test_locked_first_and_dark_after(self):
        room = Room()
        room.rest.left()
        self.assertEqual(room.done, ["lås", "släck"])
        room.rest.back()
        self.assertEqual(room.done, ["lås", "släck", "tänd"])

    def test_the_screen_stays_lit_until_it_is_locked(self):
        room = Room(slow=True)
        room.rest.left()
        self.assertEqual(room.done, ["lås"])
        room.waiting.pop()()
        self.assertEqual(room.done, ["lås", "släck"])

    def test_someone_who_comes_back_while_it_locks_does_not_get_a_dark_screen(self):
        room = Room(slow=True)
        room.rest.left()
        room.rest.back()
        room.waiting.pop()()
        self.assertEqual(room.done, ["lås"])

    def test_coming_back_to_a_lit_screen_does_nothing(self):
        room = Room()
        room.rest.back()
        self.assertEqual(room.done, [])

    def test_dark_again_when_the_locked_computer_is_left_once_more(self):
        room = Room()
        for _ in range(2):
            room.rest.left()
            room.rest.back()
        self.assertEqual(room.done, ["lås", "släck", "tänd"] * 2)

    def test_a_full_screen_waits_but_not_all_night(self):
        room = Room(busy=lambda: True)
        room.rest.left()
        for _ in range(rest.FULL_SCREEN - 1):
            room.minute()
        self.assertEqual(room.done, [])
        room.minute()
        self.assertEqual(room.done, ["lås", "släck"])
        self.assertEqual(room.timers, [])

    def test_the_game_ends_and_nobody_is_there(self):
        playing = [True]
        room = Room(busy=lambda: playing[0])
        room.rest.left()
        room.minute()
        playing[0] = False
        room.minute()
        self.assertEqual(room.done, ["lås", "släck"])

    def test_a_timer_from_an_earlier_absence_does_nothing(self):
        busy = [True]
        room = Room(busy=lambda: busy[0])
        room.rest.left()
        room.rest.back()
        busy[0] = False
        room.minute()
        self.assertEqual(room.done, [])


class Compositor:
    """The other end of the socket: what KLART asked for, and the answers Wayfire and Labwc give."""

    def __init__(self, *interfaces):
        self.asked, self.heard = b"", []
        self.client = rest.Wayland(self.take, lambda: self.heard.append("borta"), lambda: self.heard.append("här"))
        for name, interface in enumerate(interfaces, 1):
            self.lists(name, interface)

    def take(self, data):
        self.asked += data

    def requests(self):
        """[(object, opcode, body)] since the last time, and every length checked."""
        found, data, self.asked = [], self.asked, b""
        while data:
            target, word = struct.unpack_from("=II", data)
            size = word >> 16
            assert size >= 8 and size % 4 == 0 and size <= len(data), size
            found.append((target, word & 0xffff, data[8:size]))
            data = data[size:]
        return found

    def says(self, target, opcode, body=b""):
        return struct.pack("=II", target, (8 + len(body)) << 16 | opcode) + body

    def lists(self, name, interface):
        self.client.feed(self.says(2, 0, rest.u32(name) + rest.text(interface) + rest.u32(1)))

    def ready(self):
        self.requests()
        self.client.feed(self.says(3, 0, rest.u32(7)))
        return self.requests()


ALL = ("wl_compositor", "wl_output", "wl_seat", "ext_idle_notifier_v1", "zwlr_output_power_manager_v1")


class Wire(unittest.TestCase):
    def test_it_asks_for_the_list_and_then_only_for_what_it_uses(self):
        there = Compositor(*ALL)
        first, second, *binds = there.requests()
        self.assertEqual(first, (1, 1, rest.u32(2)))
        self.assertEqual(second, (1, 0, rest.u32(3)))
        self.assertEqual([(target, opcode) for target, opcode, _ in binds], [(2, 0)] * 4)
        self.assertFalse([body for _, _, body in binds if b"wl_compositor" in body])
        # Wayland refuses a client whose new objects are not numbered one after the other.
        self.assertEqual([struct.unpack("=I", body[-4:])[0] for _, _, body in binds], [4, 5, 6, 7])

    def test_text_is_padded_to_whole_words(self):
        for word, size in (("abc", 8), ("abcd", 12), ("wl_seat", 12)):
            self.assertEqual(len(rest.text(word)), size, word)

    def test_ten_minutes_in_milliseconds(self):
        there = Compositor(*ALL)
        there.client.watch(10)
        asked = there.ready()
        notice = [body for target, opcode, body in asked if target == there.client.notifier]
        self.assertEqual(notice, [rest.u32(there.client.notice) + rest.u32(600000) + rest.u32(there.client.seat)])

    def test_nobody_there_and_back(self):
        there = Compositor(*ALL)
        there.client.watch(10)
        there.ready()
        # In pieces, as a socket may give it.
        data = there.says(there.client.notice, 0) + there.says(there.client.notice, 1)
        for n in range(len(data)):
            there.client.feed(data[n:n + 1])
        self.assertEqual(there.heard, ["borta", "här"])

    def test_never_asks_for_nothing_and_a_new_time_replaces_the_old(self):
        there = Compositor(*ALL)
        there.client.watch(0)
        self.assertFalse([1 for target, _, _ in there.ready() if target == there.client.notifier])
        there.client.watch(5)
        old = there.client.notice
        there.requests()
        there.client.watch(30)
        self.assertEqual([(target, opcode) for target, opcode, _ in there.requests()],
                         [(old, 0), (there.client.notifier, 1)])
        there.client.feed(there.says(old, 0))  # On its way when the old one was given up.
        self.assertEqual(there.heard, [])
        there.client.watch(0)
        self.assertEqual(there.client.notice, 0)

    def test_every_screen_goes_dark_also_one_connected_later(self):
        there = Compositor(*ALL)
        there.ready()
        there.lists(9, "wl_output")
        there.requests()
        there.client.screens(False)
        self.assertEqual([(opcode, body) for _, opcode, body in there.requests()], [(0, rest.u32(0))] * 2)
        there.client.feed(there.says(2, 1, rest.u32(9)))  # Unplugged.
        there.requests()
        there.client.screens(True)
        self.assertEqual([(opcode, body) for _, opcode, body in there.requests()], [(0, rest.u32(1))])

    def test_the_screens_are_lit_when_the_desktop_starts_again(self):
        # klart-vakt starts it again after an error. If that was with dark screens, nobody else lights them.
        there = Compositor(*ALL)
        asked = there.ready()
        switch = list(there.client.switches.values())[0]
        self.assertIn((switch, 0, rest.u32(1)), asked)

    def test_a_screen_without_a_switch_is_left_alone(self):
        there = Compositor(*ALL)
        there.ready()
        switch = list(there.client.switches.values())[0]
        there.client.feed(there.says(switch, 1))
        there.requests()
        there.client.screens(False)
        self.assertEqual(there.requests(), [])

    def test_a_compositor_without_the_words(self):
        there = Compositor("wl_output", "wl_seat")
        there.client.watch(10)
        there.ready()
        there.client.screens(False)
        self.assertEqual(there.requests(), [])
        self.assertEqual(there.client.missing(), ["ext_idle_notifier_v1", "zwlr_output_power_manager_v1"])

    def test_an_error_is_read_and_nonsense_is_refused(self):
        there = Compositor(*ALL)
        there.client.feed(there.says(1, 0, rest.u32(5) + rest.u32(0) + rest.text("fel")))
        self.assertEqual(there.client.error, "fel")
        with self.assertRaises(ValueError):
            there.client.feed(struct.pack("=II", 2, 4 << 16))


class Locked(unittest.TestCase):
    def test_only_a_living_swaylock_of_ones_own(self):
        with tempfile.TemporaryDirectory() as place:
            proc = Path(place)

            def runs(pid, name, state):
                (proc / str(pid)).mkdir(exist_ok=True)
                (proc / str(pid) / "stat").write_text(f"{pid} ({name}) {state} 1 1\n")
            runs(1, "systemd", "S")
            runs(20, "a) swaylock (b", "S")
            runs(30, "swaylock", "Z")  # Ended, and nobody has asked how it went.
            self.assertFalse(rest.locked(proc))
            runs(40, "swaylock", "S")
            self.assertTrue(rest.locked(proc))
            self.assertFalse(rest.locked(proc, user=os.getuid() + 1))


class Error(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


class Logind:
    """GLib, Gio and the system bus in one: hands out a descriptor that says when it is closed."""
    Error, PRIORITY = Error, 0

    def __init__(self, refuses=False):
        self.refuses, self.pipes, self.calls = refuses, [], []
        self.BusType = type("BusType", (), {"SYSTEM": 1})
        self.DBusSignalFlags = self.DBusCallFlags = type("Flags", (), {"NONE": 0})

    def Variant(self, _kind, value):  # noqa: N802  GLib's name.
        return value

    VariantType = staticmethod(lambda kind: kind)

    def bus_get(self, _kind, _cancel, call):
        call(None, None)

    def bus_get_finish(self, _result):
        return self

    def signal_subscribe(self, *words):
        self.subscribed, self.signal = words[:4], words[-1]

    def call_with_unix_fd_list(self, *words):
        self.calls.append((words[3], words[4]))
        words[-1](self, None)

    def call_with_unix_fd_list_finish(self, _result):
        if self.refuses:
            raise Error("nej")
        read, write = os.pipe()
        os.set_blocking(read, False)
        self.pipes.append(read)
        return type("Answer", (), {"unpack": lambda _self: (0,)})(), type("List", (), {"get": lambda _self, _n: write})()

    def holds(self):
        """How many of the delays KLART still holds: an open pipe has nothing to read."""
        count = 0
        for pipe in self.pipes:
            try:
                os.read(pipe, 1)
            except BlockingIOError:
                count += 1
        return count

    def sleeps(self, soon):
        self.signal(None, None, None, None, None, type("Value", (), {"unpack": lambda _self: (soon,)})())


class BeforeSleep(unittest.TestCase):
    def test_the_computer_waits_until_the_screen_is_locked(self):
        logind, locking, woke = Logind(), [], []
        rest.Sleep(locking.append, lambda: woke.append(1), logind, logind)
        self.assertEqual(logind.calls, [("Inhibit", ("sleep", "KLART", "Låser skärmen", "delay"))])
        self.assertEqual(logind.subscribed[2], "PrepareForSleep")
        self.assertEqual(logind.holds(), 1)
        logind.sleeps(True)
        self.assertEqual((len(locking), logind.holds()), (1, 1), "it may not sleep before the lock is up")
        locking.pop()()
        self.assertEqual(logind.holds(), 0, "it may sleep now")
        logind.sleeps(False)
        self.assertEqual((woke, logind.holds()), ([1], 1), "and the next time as well")
        for pipe in logind.pipes:
            os.close(pipe)

    def test_a_lock_that_never_answers_does_not_pile_up(self):
        logind = Logind()
        rest.Sleep(lambda done: None, lambda: None, logind, logind)
        for _ in range(3):
            logind.sleeps(True)
            logind.sleeps(False)
        self.assertEqual(logind.holds(), 1)
        for pipe in logind.pipes:
            os.close(pipe)

    def test_the_log_is_for_people(self):
        name = "GDBus.Error:org.freedesktop.DBus.Error.ServiceUnknown: "
        self.assertEqual(rest.said(Error(name + "The name is not activatable")), "The name is not activatable")
        self.assertEqual(rest.said(Error("nej")), "nej")

    def test_without_logind_it_still_locks(self):
        logind, locking = Logind(refuses=True), []
        rest.Sleep(locking.append, lambda: None, logind, logind)
        logind.sleeps(True)
        locking.pop()()


if __name__ == "__main__":
    unittest.main()
