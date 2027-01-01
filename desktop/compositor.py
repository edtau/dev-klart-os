"""What KLART asks Wayfire about windows: where they are, and to put one somewhere else. No GTK here.

A Wayland program can neither see nor move windows, not even its own. Wayfire answers these questions
on a socket that only the person's own programs can open (the plugins ipc and ipc-rules, wayfire.py).
Labwc has nothing like it: there is no socket, every question raises OSError, and the windows stay
where they open.

One question takes a few tenths of a millisecond, and never more than WAIT: the desktop asks.
"""
import json
import os
import socket
import struct

WAIT = .3  # Seconds. A compositor that does not answer must not stop the desktop.
MOST = 8 << 20  # Bytes in an answer.


def there():
    """Whether windows can be moved here at all."""
    return os.path.exists(os.environ.get("WAYFIRE_SOCKET") or "/nonexistent")


class Wayfire:
    def __init__(self, path=None):
        self.path = path or os.environ.get("WAYFIRE_SOCKET", "")
        self.line = None

    def ask(self, method, **data):
        if not self.path:
            raise OSError("no Wayfire")
        for fresh in (self.line is None, True):
            try:
                if self.line is None:
                    self.line = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    self.line.settimeout(WAIT)
                    self.line.connect(self.path)
                message = json.dumps({"method": method, "data": data}).encode()
                self.line.sendall(struct.pack("=I", len(message)) + message)
                size = struct.unpack("=I", self.read(4))[0]
                if size > MOST:
                    raise OSError("too long an answer")
                answer = json.loads(self.read(size))
                break
            except (OSError, ValueError, struct.error) as err:
                self.close()
                if fresh:  # The line was new: it is not that it had gone stale.
                    raise OSError(str(err)) from err
        if isinstance(answer, dict) and "error" in answer:
            raise OSError(answer["error"])
        return answer

    def read(self, size):
        pieces = []
        while size:
            piece = self.line.recv(min(size, 1 << 16))
            if not piece:
                raise OSError("Wayfire closed the line")
            pieces.append(piece)
            size -= len(piece)
        return b"".join(pieces)

    def close(self):
        if self.line is not None:
            self.line.close()
            self.line = None

    # -------------------------------------------------------------- windows
    def views(self):
        """The programs' windows, the one used last first."""
        found = [view for view in self.ask("window-rules/list-views")
                 if view.get("role") == "toplevel" and view.get("mapped")]
        return sorted(found, key=lambda view: -view.get("last-focus-timestamp", 0))

    def screens(self):
        """{id: (x, y, width, height)} of what each screen has for windows."""
        return {one["id"]: box(one["workarea"]) for one in self.ask("window-rules/list-outputs")}

    def place(self, view, where):
        """Move and resize a window. where: (x, y, width, height) on its screen."""
        x, y, width, height = map(round, where)
        self.ask("window-rules/configure-view", id=view, geometry={"x": x, "y": y, "width": width, "height": height})

    def focus(self, view):
        self.ask("window-rules/focus-view", id=view)


def box(geometry):
    return tuple(geometry[side] for side in ("x", "y", "width", "height"))


def share(where, screen):
    """A window's place as parts of the screen, so it fits another screen too."""
    (x, y, width, height), (left, top, wide, high) = where, screen
    return [round(part, 4) for part in ((x - left) / wide, (y - top) / high, width / wide, height / high)]


def real(part, screen):
    """And back to points. Never outside the screen, and never smaller than can be used."""
    left, top, wide, high = screen
    width, height = min(wide, max(200, part[2] * wide)), min(high, max(120, part[3] * high))
    x = min(max(0, part[0] * wide), wide - width)
    y = min(max(0, part[1] * high), high - height)
    return left + x, top + y, width, height
