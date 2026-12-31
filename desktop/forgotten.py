"""A laptop left on its battery: ten quiet minutes in the dark, and it goes to sleep.

Dark and locked (rest.py) it still uses its battery, and one forgotten in the evening is empty in the
morning. So once the screens are dark it is asked, once a minute, whether anything is going on: the
charger, a download, a film being rendered, music, a recording. Ten minutes in a row without any of it,
and the computer sleeps, with everything still open. A computer without a battery is never asked.

No GTK and no GLib here: rest.Keeper has the clock.
"""
from pathlib import Path

import battery
import sound

QUIET = 10  # Minutes in a row.
CORES = .3  # More of one processor core than this, for a minute, is work.
BYTES = 3_000_000  # And so is more than this over the network in a minute.


def worked(proc=Path("/proc")):
    """Ticks the processor has worked and passed, in all its cores together, since the start."""
    times = [int(word) for word in (proc / "stat").read_text().split("\n", 1)[0].split()[1:9]]
    return sum(times) - times[3] - times[4], sum(times)  # Neither idle nor waiting for a disk.


def sent(proc=Path("/proc")):
    """Bytes to and from the network since the start, but not what programs here send each other."""
    total = 0
    for line in (proc / "net/dev").read_text().splitlines()[2:]:
        name, _, numbers = line.partition(":")
        if name.strip() != "lo":
            total += int(numbers.split()[0]) + int(numbers.split()[8])
    return total


class Work:
    """calm() is asked once a minute: whether nothing has gone on since it was last asked."""

    def __init__(self, cores, proc=Path("/proc"), look=lambda: battery.read(), playing=sound.playing):
        self.cores, self.proc, self.look, self.playing = cores, proc, look, playing
        self.last = None

    def calm(self):
        last, self.last = self.last, (*worked(self.proc), sent(self.proc))
        power = self.look()
        if last is None or power is None or power.mains:
            return False
        busy, passed, moved = (now - then for now, then in zip(self.last, last))
        return (busy * self.cores <= CORES * max(1, passed) and moved <= BYTES
                and not self.playing())  # Asked last: it starts a program.


class Forgotten:
    """dark(True) when the screens go dark and dark(False) when they are lit. sleep() puts the computer
    to sleep, and later(minutes, call) is a timer. A sleep that something held back is tried again
    after ten more quiet minutes."""

    def __init__(self, calm, sleep, later):
        self.calm, self.sleep, self.later = calm, sleep, later
        self.turn = 0  # As in rest.Rest: a timer from an earlier darkness does nothing.

    def dark(self, dark):
        self.turn += 1
        if dark:
            self.calm()  # From here it is counted.
            self.wait(self.turn, 0)

    def wait(self, turn, quiet):
        self.later(1, lambda: self.look(turn, quiet))

    def look(self, turn, quiet):
        if turn != self.turn:
            return
        quiet = quiet + 1 if self.calm() else 0
        if quiet >= QUIET:
            quiet = 0
            self.sleep()
        self.wait(turn, quiet)
