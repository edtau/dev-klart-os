"""The password question: KLART asks for it itself when something needs the administrator's rights.

Installing a program, or a system tool changing the network, goes through polkit, which asks an
agent in the session for the password. lxpolkit did that, with its own look and words and a process
of its own from login on. This is the agent instead: the desktop registers it (start), polkit calls
it, and authwindow.py shows KLART's own window. No GTK here.

The password never comes further than the window: it goes on stdin to polkit's own helper, which is
setuid root, checks it with PAM and tells polkit. Nothing is written, logged or kept. Without the
helper, or when polkit does not take the agent, lxpolkit is started as before.
"""
from dataclasses import dataclass
import os
import pwd
import re
import shutil
import stat
import subprocess
import sys

try:
    from gi.repository import Gio, GLib
except ImportError:  # Where only the logic is tested.
    Gio = GLib = None

HELPER = "/usr/lib/polkit-1/polkit-agent-helper-1"
NAME, AUTHORITY = "org.freedesktop.PolicyKit1", "/org/freedesktop/PolicyKit1/Authority"
PATH = "/se/klart/Losenord"
# What klart-program was asked to do, in the message (packaging/se.klart.program.policy).
STORE = re.compile(r"/klart-program (install|remove) ([a-z0-9-]+)$")
CANCELLED, FAILED = NAME + ".Error.Cancelled", NAME + ".Error.Failed"
XML = """<node><interface name="org.freedesktop.PolicyKit1.AuthenticationAgent">
<method name="BeginAuthentication"><arg type="s" name="action_id" direction="in"/>
<arg type="s" name="message" direction="in"/><arg type="s" name="icon_name" direction="in"/>
<arg type="a{ss}" name="details" direction="in"/><arg type="s" name="cookie" direction="in"/>
<arg type="a(sa{sv})" name="identities" direction="in"/></method>
<method name="CancelAuthentication"><arg type="s" name="cookie" direction="in"/></method>
</interface></node>"""


@dataclass
class Request:
    """One question from polkit: what wants to be done, and who may answer for it."""
    action: str
    message: str  # polkit's sentence, in the session's language where the program has it.
    cookie: str
    user: str  # Whose password: yours when you may, otherwise an administrator's.
    answer: object = None  # answer(True, False or None): allowed, failed, cancelled.


def session(env=os.environ):
    """The session as polkit names it, or None outside one."""
    found = env.get("XDG_SESSION_ID", "")
    return ("unix-session", {"session-id": GLib.Variant("s", found)}) if found else None


def usable(helper):
    """polkit's helper is there and may check a password: setuid root. A later polkit does it another
    way, which lxpolkit follows with polkit's own library."""
    try:
        found = os.stat(helper)
    except OSError:
        return False
    return found.st_uid == 0 and bool(found.st_mode & stat.S_ISUID)


def who(identities, me=None, name=lambda uid: pwd.getpwuid(uid).pw_name):
    """Whose password to ask for, of those polkit accepts: your own first, else the first person who
    exists. None when there is nobody."""
    me = os.getuid() if me is None else me
    uids = [details["uid"] for kind, details in identities if kind == "unix-user" and "uid" in details]
    for uid in sorted(uids, key=lambda uid: uid != me):
        try:
            return name(uid)
        except KeyError:
            continue
    return None


def words(request, T, offers):
    """(heading, sentence) for the window. KLART's own requests say what will happen, "Installera
    GIMP"; another program's comes with polkit's sentence about it. offers: catalog.BY_KEY."""
    ask = T("Skriv ditt lösenord för att fortsätta.")
    if request.action == "se.klart.program":
        found = STORE.search(request.message)
        if found and found[2] in offers:
            import lang
            name = offers[found[2]].title(lang.current())
            return (T("Installera {name}", name=name) if found[1] == "install" else T("Ta bort {name}", name=name)), ask
        return T("Lösenord behövs"), ask
    return T("Lösenord behövs"), request.message or ask


class Conversation:
    """One try at the password, with polkit's helper: it says what PAM asks for, takes the answer and
    tells polkit itself when it was right. asked(text, hidden), told(text) and done(ok, was asked)
    are called as it goes on."""

    def __init__(self, request, asked, told, done, helper=HELPER):
        self.asked, self.told, self.done, self.prompted = asked, told, done, False
        self.process = Gio.Subprocess.new([helper, request.user], Gio.SubprocessFlags.STDIN_PIPE
                                          | Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
        self.lines = Gio.DataInputStream.new(self.process.get_stdout_pipe())
        self.send(request.cookie)
        self.read()

    def send(self, text):
        try:
            self.process.get_stdin_pipe().write_all((text + "\n").encode(), None)
        except GLib.Error:
            pass  # The helper has gone: the end of its lines says so.

    def read(self):
        self.lines.read_line_async(GLib.PRIORITY_DEFAULT, None, self.line)

    def line(self, stream, result):
        if self.done is None:
            return
        try:
            line, _length = stream.read_line_finish_utf8(result)
        except GLib.Error:
            line = None
        kind, _space, text = (line or "").partition(" ")
        if line is None or kind in ("SUCCESS", "FAILURE"):
            done, self.done = self.done, None
            done(kind == "SUCCESS", self.prompted)
            return
        text = GLib.strcompress(text).strip()
        if kind in ("PAM_PROMPT_ECHO_OFF", "PAM_PROMPT_ECHO_ON"):
            self.prompted = True
            self.asked(text, kind.endswith("OFF"))
        elif kind in ("PAM_ERROR_MSG", "PAM_TEXT_INFO") and text:
            self.told(text)
        self.read()

    def stop(self):
        self.done = None
        self.process.force_exit()


class Agent:
    """What polkit talks to. ask(request) opens a window and close(cookie) takes it away; one
    question at a time, the next when the one before it is answered."""

    def __init__(self, ask, close, reserve, subject=None, helper=HELPER):
        self.ask, self.close, self.reserve = ask, close, reserve
        self.subject = subject or session()
        self.waiting, self.owner, self.bus = [], None, None
        if self.subject is None or not usable(helper):
            self.give_up("no session or no helper")
            return
        Gio.bus_get(Gio.BusType.SYSTEM, None, self.connected)

    def give_up(self, why):
        """polkit's question must have a window: lxpolkit's, when this one cannot."""
        print("KLART: lxpolkit asks for the password:", why, file=sys.stderr, flush=True)
        reserve, self.reserve = self.reserve, None
        if reserve:
            reserve()

    def connected(self, _source, result):
        try:
            self.bus = Gio.bus_get_finish(result)
            interface = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
            self.bus.register_object(PATH, interface, self.called, None, None)
        except (GLib.Error, TypeError) as err:
            self.give_up(err)
            return
        # Again every time polkit starts: after an update of it, the new one knows of no agent.
        Gio.bus_watch_name_on_connection(self.bus, NAME, Gio.BusNameWatcherFlags.AUTO_START,
                                         self.register, self.vanished)

    def vanished(self, *_):
        self.owner = None

    def register(self, bus, _name, owner):
        self.owner = owner
        kind, details = self.subject
        language = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "C"
        bus.call(NAME, AUTHORITY, NAME + ".Authority", "RegisterAuthenticationAgent",
                 GLib.Variant("((sa{sv})ss)", ((kind, details), language, PATH)), None,
                 Gio.DBusCallFlags.NONE, -1, None, self.registered)

    def registered(self, bus, result):
        try:
            bus.call_finish(result)
        except GLib.Error as err:
            if "already exists" in err.message:  # Another agent, started by a file of your own.
                print("KLART: another program asks for the password:", err.message, file=sys.stderr, flush=True)
            else:
                self.give_up(err.message)

    def called(self, _bus, sender, _path, _interface, method, parameters, invocation):
        if sender != self.owner:  # Only polkit asks for passwords.
            invocation.return_dbus_error(FAILED, "Not polkit")
            return
        values = parameters.unpack()
        if method == "CancelAuthentication":
            self.cancel(values[0])
            invocation.return_value(None)
            return
        action, message, _icon, _details, cookie, identities = values
        user = who(identities)
        if user is None:
            invocation.return_dbus_error(FAILED, "Nobody to ask")
            return
        request = Request(action, message, cookie, user)
        request.answer = lambda ok: self.answered(request, invocation, ok)
        self.waiting.append(request)
        if len(self.waiting) == 1:
            self.ask(request)

    def answered(self, request, invocation, ok):
        """The window is done. polkit knows already, from the helper, whether the password was right."""
        if request not in self.waiting:
            return
        first = self.waiting[0] is request
        self.waiting.remove(request)
        if ok is None:
            invocation.return_dbus_error(CANCELLED, "Cancelled")
        elif ok:
            invocation.return_value(None)
        else:
            invocation.return_dbus_error(FAILED, "Failed")
        if first and self.waiting:
            self.ask(self.waiting[0])

    def cancel(self, cookie):
        """The program that asked has gone, or waited long enough."""
        for request in list(self.waiting):
            if request.cookie == cookie:
                self.close(request)
                request.answer(None)


def lxpolkit():
    """The agent in reserve, as foot is for the terminal."""
    if shutil.which("lxpolkit"):
        subprocess.Popen(["lxpolkit"], stdin=subprocess.DEVNULL, start_new_session=True)


def start(app):
    """The desktop's agent (ui.Session)."""
    windows = {}

    def ask(request):
        import authwindow  # Loaded with the first question: the desktop alone stays small.
        windows[request.cookie] = authwindow.Window(app, request, lambda: windows.pop(request.cookie, None))

    def close(request):
        window = windows.pop(request.cookie, None)
        if window is not None:
            window.leave()
    return Agent(ask, close, lxpolkit)
