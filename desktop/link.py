"""Samma bord: how computers at home find each other and talk. No GTK here.

Nothing here is on until two computers have been made known to each other, and nothing goes outside the home:
  A code of twelve letters is shown on one and written on the other. From it both work out the same key, which is
  used once, to hand over a real one: 32 random bytes that only these two have.
  After that everything between them goes through TLS 1.3 with that key. Who does not have it gets no further than
  the handshake, and both know that the other one has it. There are no certificates, no account and no server.
  They find each other by a call on the home network. It says nothing but that a computer is here: who it is can
  only be told by the one that has the key. Only private addresses are called and answered.

The computer whose number is lower goes through the pages (table.together). The other calls when it has something
new. So two are never in each other's way.
"""
import fcntl
import hashlib
import hmac
import ipaddress
import json
from pathlib import Path
import secrets
import select
import socket
import ssl
import struct
import threading
import time

from lang import T
from model import write_atomic
import table

CALL, TALK = 47820, 47821  # The ports: where they call, and where they talk.
MAGIC = b"KLART8"
HERE, KNOWN, PAIR = b"H", b"A", b"P"  # I am here; so am I; I have a code.
LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # None that is taken for another.
CODE, MINUTES = 12, 5
MOST_LINE, MOST_DATA = 8 * 1024 * 1024, table.LARGEST
SLOW = 20  # Seconds without an answer.


def possible():
    """Python 3.13 and OpenSSL with keys that are known beforehand, as in Debian 13."""
    return getattr(ssl, "HAS_PSK", False) and hasattr(ssl.SSLContext, "set_psk_server_callback")


def home(address):
    """Whether an address is in a network of one's own."""
    try:
        found = ipaddress.ip_address(address)
    except ValueError:
        return False
    return found.version == 4 and (found.is_private or found.is_link_local) and not found.is_unspecified


def new_code():
    return "".join(secrets.choice(LETTERS) for _ in range(CODE))


def shown(code):
    return " ".join(code[n:n + 4] for n in range(0, len(code), 4))


def key_of(code):
    """The key a code gives. Slow to work out, so that it cannot be guessed from what is heard on the network."""
    bare = "".join(letter for letter in code.upper() if letter.isalnum())
    return hashlib.scrypt(bare.encode(), salt=b"KLART Samma bord", n=2 ** 15, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32)


def right_form(code):
    bare = [letter for letter in code.upper() if letter.isalnum()]
    return len(bare) == CODE and all(letter in LETTERS for letter in bare)


class Known:
    """The computers this one shares its table with, in a file only its owner can read."""

    def __init__(self, path):
        self.path = Path(path)
        try:
            found = json.loads(self.path.read_text(encoding="utf-8"))
            self.id, self.pairs = str(found["id"]), [dict(id=str(one["id"]), name=str(one["name"]), key=str(one["key"])) for one in found["pairs"]]
        except (OSError, ValueError, KeyError, TypeError):
            self.id, self.pairs = secrets.token_hex(16), []

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(self.path, json.dumps({"id": self.id, "pairs": self.pairs}, ensure_ascii=False))  # 0600.

    def add(self, number, name, key):
        self.pairs = [one for one in self.pairs if one["id"] != number] + [{"id": number, "name": clean(name), "key": key.hex()}]
        self.save()

    def forget(self, number):
        self.pairs = [one for one in self.pairs if one["id"] != number]
        self.save()

    def find(self, number):
        return next((one for one in self.pairs if one["id"] == number), None)


def clean(name):
    """Another computer's name, to be shown."""
    return "".join(letter for letter in str(name) if letter.isprintable())[:40].strip() or T("en annan dator")


# ------------------------------------------------------------------ calling
def places():
    """Where to call: the broadcast address of every network of one's own that this computer is in."""
    found = set()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        for _number, name in socket.if_nameindex():
            try:
                request = struct.pack("256s", name.encode()[:15])
                address = socket.inet_ntoa(fcntl.ioctl(probe, 0x8915, request)[20:24])  # SIOCGIFADDR
                wide = socket.inet_ntoa(fcntl.ioctl(probe, 0x8919, request)[20:24])  # SIOCGIFBRDADDR
            except OSError:
                continue
            if home(address) and not address.startswith("127.") and wide != "0.0.0.0":
                found.add(wide)
    return sorted(found)


def call(kind, port, keys, me=""):
    """A call: that someone is here, and proof for those that have a key. me: this computer's number, which is in
    the proof, so that no computer takes its own call for the other one's: they have the same key."""
    head = MAGIC + kind + struct.pack("!H", port) + secrets.token_bytes(16)
    return head + b"".join(hmac.digest(key, head + me.encode(), "sha256")[:16] for key in keys[:32])


def heard(data, keys):
    """(kind, port, whose) or None. keys: [(the other one's number, the key)]; "code" for a code's."""
    if len(data) < 41 or len(data) > 25 + 32 * 16 or data[:6] != MAGIC or (len(data) - 25) % 16:
        return None
    head, tags = data[:25], [data[n:n + 16] for n in range(25, len(data), 16)]
    for which, key in keys:
        proof = hmac.digest(key, head + which.encode(), "sha256")[:16]
        if any(hmac.compare_digest(proof, tag) for tag in tags):
            return head[6:7], struct.unpack("!H", head[7:9])[0], which
    return None


# ------------------------------------------------------------------ talking
def context(server):
    made = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    made.minimum_version = ssl.TLSVersion.TLSv1_3
    if not server:
        made.check_hostname = False
    made.verify_mode = ssl.CERT_NONE  # No certificates: the key is the proof, for both.
    made.options |= ssl.OP_NO_TICKET
    return made


def connect(address, port, identity, key):
    made = context(False)
    made.set_psk_client_callback(lambda _hint: (identity, key))
    line = socket.create_connection((address, port), timeout=SLOW)
    try:
        safe = made.wrap_socket(line)
        if safe.getpeercert(binary_form=True) is not None or safe.version() != "TLSv1.3":
            raise OSError("the other one did not show that it has the key")  # It came with a certificate instead.
        return safe
    except (OSError, ssl.SSLError):
        line.close()
        raise


class Line:
    """Messages over a connection: a length, a few words in JSON, and what is in a file."""

    def __init__(self, sock):
        self.sock = sock
        sock.settimeout(SLOW)

    def say(self, words, data=b""):
        text = json.dumps({**words, "size": len(data)}, ensure_ascii=False).encode()
        self.sock.sendall(struct.pack("!I", len(text)) + text + data)

    def hear(self):
        size = struct.unpack("!I", self.exactly(4))[0]
        if size > MOST_LINE:
            raise OSError("too much at once")
        words = json.loads(self.exactly(size))
        if not isinstance(words, dict) or not isinstance(words.get("size"), int) or not 0 <= words["size"] <= MOST_DATA:
            raise OSError("not understood")
        return words, self.exactly(words["size"])

    def exactly(self, size):
        out = bytearray()
        while len(out) < size:
            part = self.sock.recv(min(size - len(out), 1 << 20))
            if not part:
                raise OSError("the other one is gone")
            out += part
        return bytes(out)

    def ask(self, data=b"", **words):
        self.say(words, data)
        answer, more = self.hear()
        if answer.get("error") == "changed":
            raise table.Changed(words.get("name"))
        if answer.get("error"):
            raise OSError(str(answer["error"])[:200])
        return answer, more

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


class There:
    """The other computer's pages, with the same functions as table.Folder."""

    def __init__(self, line):
        self.line = line

    def listing_and_clock(self):
        before = time.time()
        words, _ = self.line.ask(do="list")
        files = {name: (str(value), float(when)) for name, (value, when) in words["files"].items() if table.allowed(name)}
        return files, (before + time.time()) / 2 - float(words["now"])

    def read(self, name):
        return self.line.ask(do="read", name=name)[1]

    def take(self, name, data, was, layer=None):
        self.line.ask(data, do="take", name=name, was=was, layer=layer)

    def remove(self, name, was):
        self.line.ask(do="remove", name=name, was=was)

    def move(self, name, to, was):
        self.line.ask(do="move", name=name, to=to, was=was)

    def agreed(self, files):
        self.line.ask(do="agreed", files=files)


def answer(line, folder, agreed, place):
    """Does what the other one asks for, until it is done. place(theirs): gives this one's, and takes theirs.
    Returns how many pages were changed here."""
    count = 0
    while True:
        try:
            words, data = line.hear()
        except OSError:
            return count
        do, name, was = words.get("do"), words.get("name"), str(words.get("was") or "")
        try:
            if do == "list":
                line.say({"files": folder.listing(), "now": time.time()})
            elif do == "read":
                line.say({}, folder.read(name))
            elif do == "take":
                layer = words.get("layer")
                folder.take(name, data, was, (str(layer[0])[:80], str(layer[1])) if layer else None)
                line.say({})
            elif do == "remove":
                folder.remove(name, was)
                line.say({})
            elif do == "move":
                folder.move(name, words.get("to"), was)
                line.say({})
            elif do == "agreed":
                files = {name: str(value) for name, value in words["files"].items() if table.allowed(name)}
                there = {name: value for name, (value, _when) in folder.listing().items()}
                agreed.keep({name: value for name, value in files.items() if there.get(name) == value or value in agreed.files.values()}, folder.read)
                line.say({})
            elif do == "place":
                line.say({"place": place(words.get("place"))})
            else:
                line.say({})
                return count
            count += do in ("take", "remove", "move")
        except table.Changed:
            line.say({"error": "changed"})
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
            line.say({"error": type(err).__name__})


class Table:
    """This computer at the table. Everything here runs in threads of its own; told() is how it speaks to the desktop.

    told(what, **more): "pairs" when a computer came or went, "met" after the pages were gone through.
    place(theirs): the page that is open here and where in it, and takes the other one's."""

    def __init__(self, folder, known, state, told=lambda *_a, **_k: None, place=lambda theirs: None, call_port=CALL, talk_port=TALK, call_to=places):
        self.folder, self.known, self.state = folder, known, Path(state)
        self.told, self.place, self.call_port, self.talk_port, self.call_to = told, place, call_port, talk_port, call_to
        self.running, self.where, self.busy, self.wake = False, {}, threading.Lock(), threading.Event()
        self.news_at, self.calling, self.again = 0, False, 0
        self.code_key, self.code_until, self.wrong = None, 0, 0
        self.agreements = {}

    # -------------------------------------------------- on and off
    def start(self):
        if self.running or not possible():
            return
        self.ear = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.ear.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.ear.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.ear.bind(("", self.call_port))
        self.door = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.door.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.door.bind(("", self.talk_port))
        except OSError:
            self.door.bind(("", 0))
        self.door.listen(4)
        self.talk_port = self.door.getsockname()[1]
        self.bell, rung = socket.socketpair()  # Rung to end: a closed socket wakes nobody that waits for it.
        self.running = True
        self.listening = threading.Thread(target=self.listen, args=(self.ear, self.door, rung), name="klart-bord", daemon=True)
        self.listening.start()
        threading.Thread(target=self.meetings, args=(self.ear,), name="klart-moten", daemon=True).start()
        self.news(0)

    def stop(self):
        if not self.running:
            return
        self.running = False
        self.wake.set()
        self.bell.close()
        self.listening.join(2)

    def rest(self):
        """Nothing is open to the network while there is nobody to talk to."""
        if not self.known.pairs and self.code_key is None:
            self.stop()

    # -------------------------------------------------- listening
    def keys(self):
        found = [(one["id"], bytes.fromhex(one["key"])) for one in self.known.pairs]
        if self.code_key and time.monotonic() < self.code_until:
            found.append(("code", self.code_key))
        return found

    def listen(self, ear, door, rung):
        """Sleeps until somebody calls, knocks or rings. Nothing is done on a clock."""
        while True:
            try:
                ready, _, _ = select.select([ear, door, rung], [], [])
                if rung in ready:
                    for sock in (ear, door, rung):
                        sock.close()
                    return
                for sock in ready:
                    if sock is ear:
                        data, sender = ear.recvfrom(2048)
                        if home(sender[0]):
                            self.hear(data, sender)
                    else:
                        line, sender = door.accept()
                        if not home(sender[0]):
                            line.close()
                            continue
                        threading.Thread(target=self.welcome, args=(line,), name="klart-gast", daemon=True).start()
            except (OSError, ValueError):
                time.sleep(.2)

    def hear(self, data, sender):
        found = heard(data, self.keys())
        if found is None:
            return
        kind, port, which = found
        if which == "code":
            if kind == PAIR:
                self.ear.sendto(call(KNOWN, self.talk_port, [self.code_key], "code"), sender)
            return
        new = self.where.get(which) != (sender[0], port)
        self.where[which] = sender[0], port
        if kind == HERE:
            if which > self.known.id:
                self.soon()
            elif new or time.monotonic() - self.again > 1:
                self.again = time.monotonic()
                self.ear.sendto(call(KNOWN, self.talk_port, [key for number, key in self.keys() if number == which], self.known.id), sender)
        elif which > self.known.id:
            self.soon()

    def welcome(self, sock):
        """Someone knocks. Without the key nobody is let in."""
        who = []

        def key_for(identity):
            if identity == "code" and self.code_key and time.monotonic() < self.code_until:
                who.append("code")
                return self.code_key
            pair = self.known.find(identity or "")
            if pair:
                who.append(identity)
                return bytes.fromhex(pair["key"])
            return secrets.token_bytes(32)  # Nobody: it fails as with a wrong key.
        sock.settimeout(SLOW)
        try:
            made = context(True)
            made.set_psk_server_callback(key_for)
            line = Line(made.wrap_socket(sock, server_side=True))
        except (OSError, ssl.SSLError, ValueError):
            sock.close()
            if who == ["code"]:
                self.wrong += 1
                if self.wrong >= 5:  # Somebody is guessing.
                    self.hide_code()
            return
        try:
            if who[-1] == "code":
                self.hand_over(line)
            else:
                with self.busy:
                    count = answer(line, self.folder, self.agreement(who[-1]), self.place)
                self.told("met", who=who[-1], count=count)
                if count and len(self.known.pairs) > 1:  # The others are to have it too.
                    self.news(.3)
        except (OSError, ValueError, KeyError) as err:
            self.told("trouble", error=str(err))
        finally:
            line.close()
            self.rest()

    def agreement(self, number):
        if number not in self.agreements:
            self.agreements[number] = table.Agreed(self.state / number)
        return self.agreements[number]

    # -------------------------------------------------- calling and meeting
    def news(self, wait=1.0):
        """Something was written here. Told once it has been still for a moment."""
        if self.running and self.known.pairs:
            self.news_at = time.monotonic() + wait
            self.calling = True
            self.wake.set()

    def soon(self):
        self.news_at = min(self.news_at or float("inf"), time.monotonic() + .05)
        self.wake.set()

    def shout(self, kind, keys):
        data = call(kind, self.talk_port, keys, self.known.id)
        for address in {*self.call_to(), *(place for place, _port in self.where.values())}:
            try:
                self.ear.sendto(data, (address, self.call_port))
            except OSError:
                pass

    def meetings(self, ear):
        while self.running and self.ear is ear:
            left = self.news_at - time.monotonic() if self.news_at else None
            if left is None or left > 0:
                self.wake.wait(left)
                self.wake.clear()
                continue
            self.news_at = 0
            if self.calling:  # Those with a lower number come, and the others say where they are.
                self.calling = False
                self.shout(HERE, [key for number, key in self.keys() if number != "code"])
            for pair in list(self.known.pairs):
                if pair["id"] > self.known.id and pair["id"] in self.where:
                    self.meet(pair)

    def meet(self, pair):
        """Goes through the pages with one of the others."""
        address, port = self.where[pair["id"]]
        line = None
        try:
            line = Line(connect(address, port, self.known.id, bytes.fromhex(pair["key"])))
            with self.busy:
                count = table.together(self.folder, There(line), self.agreement(pair["id"]), pair["name"])
            words, _ = line.ask(do="place", place=self.place(None))
            if words.get("place"):
                self.place(words["place"])
            line.say({"do": "bye"})
            self.told("met", who=pair["id"], count=count)
            if count and len(self.known.pairs) > 1:
                self.news(.3)
        except (OSError, ssl.SSLError, ValueError, KeyError) as err:
            self.where.pop(pair["id"], None)
            self.told("trouble", error=str(err))
        finally:
            if line:
                line.close()

    # -------------------------------------------------- to be known
    def show_code(self):
        """A code to write on the other computer. It is good once, for a few minutes."""
        code = new_code()
        self.code_key, self.code_until, self.wrong = key_of(code), time.monotonic() + MINUTES * 60, 0
        self.start()
        return shown(code)

    def hide_code(self):
        self.code_key = None
        self.rest()

    def hand_over(self, line):
        """The one with the code on its screen gives the real key to the one it was written on."""
        self.code_key = None  # Good once, however this ends.
        words, _ = line.hear()
        key, number = secrets.token_bytes(32), str(words["id"])
        if len(number) != 32 or not all(letter in "0123456789abcdef" for letter in number) or number == self.known.id:
            raise ValueError("not a computer")
        line.say({"id": self.known.id, "name": self.folder.name, "key": key.hex()})
        words, _ = line.hear()
        if words.get("do") != "kept":
            return
        self.known.add(number, str(words.get("name")), key)
        self.told("pairs", name=clean(words.get("name")))
        self.news(.2)

    def write_code(self, code, seconds=8):
        """The code from the other computer. Returns its name, or raises OSError with words for the person."""
        if not right_form(code):
            raise OSError(T("Koden är tolv bokstäver och siffror."))
        key = key_of(code)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as mouth:
            mouth.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            mouth.settimeout(.5)
            found, end = None, time.monotonic() + seconds
            while found is None and time.monotonic() < end:
                for address in self.call_to():
                    try:
                        mouth.sendto(call(PAIR, 0, [key], "code"), (address, self.call_port))
                    except OSError:
                        pass
                try:
                    data, sender = mouth.recvfrom(2048)
                    told = heard(data, [("code", key)])
                    found = (sender[0], told[1]) if told and told[0] == KNOWN and home(sender[0]) else None
                except OSError:
                    continue
        if found is None:
            raise OSError(T("Ingen dator hemma visar den koden. Är de på samma nät?"))
        line = Line(connect(*found, "code", key))
        try:
            words, _ = line.ask(id=self.known.id, name=self.folder.name)
            number, real = str(words["id"]), bytes.fromhex(words["key"])
            if len(real) != 32 or len(number) != 32 or number == self.known.id:
                raise OSError(T("Det gick inte."))
            self.known.add(number, str(words.get("name")), real)
            line.say({"do": "kept", "name": self.folder.name})
        finally:
            line.close()
        self.where[number] = found
        self.start()
        self.news(.5)
        return clean(words.get("name"))


def own_name():
    return socket.gethostname().partition(".")[0] or "KLART"
