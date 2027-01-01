"""A mouse for Prova datorn and the tests: it moves, clicks and holds its button down as a hand does, through
wlr-virtual-pointer spoken directly to Labwc or Wayfire, without other packages.

    mouse = Mouse(1280, 720); mouse.drag((200, 300), (600, 300))
"""
import os
import socket
import struct
import time

LEFT, RIGHT = 0x110, 0x111


class Mouse:
    def __init__(self, width, height):
        self.size = width, height
        self.wire = socket.socket(socket.AF_UNIX)
        self.wire.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"]))
        self.send(1, 1, struct.pack("=I", 2))  # wl_display.get_registry
        found = {}
        for thing, op, body in self.until_done(3):
            if thing == 2 and op == 0:
                name, length = struct.unpack_from("=II", body)
                found[body[8:8 + length - 1].decode()] = name
        name = "zwlr_virtual_pointer_manager_v1"
        text = name.encode() + b"\0"
        text += b"\0" * (-len(text) % 4)
        self.send(2, 0, struct.pack("=II", found[name], len(name) + 1) + text + struct.pack("=II", 1, 4))  # bind
        self.send(4, 0, struct.pack("=II", 0, 5))  # create_virtual_pointer, for the seat there is
        list(self.until_done(6))

    def send(self, thing, op, body=b""):
        self.wire.sendall(struct.pack("=II", thing, (8 + len(body)) << 16 | op) + body)

    def until_done(self, number):
        """Everything said until the compositor has done all it was asked."""
        self.send(1, 0, struct.pack("=I", number))  # wl_display.sync
        heard = b""
        while True:
            heard += self.wire.recv(65536)
            while len(heard) >= 8:
                thing, word = struct.unpack_from("=II", heard)
                if len(heard) < word >> 16:
                    break
                body, heard = heard[8:word >> 16], heard[word >> 16:]
                if thing == number:
                    return
                assert thing != 1 or word & 0xffff != 0, body  # wl_display.error
                yield thing, word & 0xffff, body

    def now(self):
        return int(time.monotonic() * 1000) & 0xffffffff

    def at(self, x, y):
        self.send(5, 1, struct.pack("=5I", self.now(), round(x), round(y), *self.size))
        self.send(5, 4)

    def button(self, down, which=LEFT):
        self.send(5, 2, struct.pack("=3I", self.now(), which, int(down)))
        self.send(5, 4)

    def glide(self, start, end, turn, steps=14):
        """Moved as a hand does, a little at a time. turn(seconds) lets the program run meanwhile."""
        for n in range(1, steps + 1):
            self.at(*(a + (b - a) * n / steps for a, b in zip(start, end)))
            turn(.02)

    def drag(self, start, end, turn=time.sleep, held=lambda: None, over=.25):
        """Press, move, let go. held() runs just before the button is let go."""
        self.at(*start)
        turn(.1)
        self.button(True)
        turn(.1)
        self.glide(start, end, turn)
        turn(over)
        held()
        self.button(False)
        turn(.3)

    def click(self, at, turn=time.sleep):
        self.at(*at)
        turn(.08)
        self.button(True)
        turn(.05)
        self.button(False)
        turn(.15)
