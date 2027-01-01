"""Samma bord: the page that is open, on the phone. It is shown there and cannot be changed from it.

The phone needs no program: it opens an address that is written as a QR code in Inställningar. The address has a
secret of 128 random bits, new each time it is turned on, and whoever does not have it gets nothing, not even that
there is a page. It is answered on private addresses only, and only while Visa på telefonen is on.

A phone takes no certificate from a computer at home without a warning, so this goes over plain http: what is
written can be read by somebody else on the same network who listens for it. Inställningar says so.
"""
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import secrets
import socket
import threading
import time
from urllib.parse import unquote

from lang import T
import link
import notes

PORT = 47822
WAIT = 25  # Seconds a phone waits for something new before it asks again.
GUESTS = 12  # At once.
IMG = '<img src="bild/{n}" alt="">'


def markup(page, text, at):
    """The page as it is read, in HTML, with the cursor where it is. at: how many letters are before it."""
    out, lines, offset = [], text.split("\n"), 0
    fenced = notes.fences(lines)
    known = notes.sums.known(lines, fenced)
    pictures = [line for line, _path in notes.pictures(page, text)] if page else []
    for n, line in enumerate(lines):
        here = at - offset if 0 <= at - offset <= len(line) else None
        offset += len(line) + 1
        if n in pictures:
            out.append(IMG.format(n=pictures.index(n)) + ("<i></i>" if here is not None else ""))
            continue
        spans = notes.line_spans(line, fenced[n], n in known)
        hidden = {spot for tag, start, end in spans if tag == "syntax" for spot in range(start, end)}
        kind = next((tag for tag, _s, _e in spans if tag in ("h1", "h2", "h3", "quote")), "")
        parts = []
        for spot, letter in enumerate(line):
            if spot == here:
                parts.append("<i></i>")
            if spot in hidden:
                continue
            tags = [tag for tag, start, end in spans if start <= spot < end and tag in ("bold", "italic", "code", "answer", "done")]
            parts.append((tuple(tags), letter))
        if here == len(line):
            parts.append("<i></i>")
        row, run, now = [], "", ()
        for part in [*parts, None]:
            if isinstance(part, tuple) and part[0] == now:
                run += part[1]
                continue
            if run:
                row.append(f'<span class="{" ".join(now)}">{html.escape(run)}</span>' if now else html.escape(run))
            run, now = (part[1], part[0]) if isinstance(part, tuple) else ("", ())
            if isinstance(part, str):
                row.append(part)
        out.append(f'<p class="{kind}">{"".join(row) or "&nbsp;"}</p>')
    return "".join(out)


SHELL = """<!doctype html><html lang="{language}"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>KLART</title><style nonce="{nonce}">
:root {{ color-scheme: light dark; }}
body {{ margin: 0; padding: 32px 24px 60vh; background: {paper}; color: {ink}; font: 19px/1.55 Inter, system-ui, sans-serif; }}
h1 {{ font-size: 25px; margin: 0 0 18px; }} p {{ margin: 0; white-space: pre-wrap; overflow-wrap: break-word; }}
.h1 {{ font-size: 23px; font-weight: 650; }} .h2, .h3 {{ font-size: 20px; font-weight: 650; }} .quote {{ padding-left: 18px; font-style: italic; }}
.bold, .answer {{ font-weight: 650; }} .italic {{ font-style: italic; }} .code {{ font-family: monospace; }} .done {{ text-decoration: line-through; opacity: .7; }}
img {{ max-width: 100%; display: block; margin: 10px 0; }} #quiet {{ opacity: .7; }}
i {{ display: inline-block; width: 2px; height: 1.15em; margin-right: -2px; vertical-align: text-bottom; background: {accent}; }}
</style><h1 id="name"></h1><div id="page"></div><div id="quiet"></div><script nonce="{nonce}">
let seen = 0, near = true;
addEventListener("scroll", () => {{ const c = document.querySelector("i"); if (c) {{ const y = c.getBoundingClientRect().top; near = y > -40 && y < innerHeight + 40; }} }}, {{passive: true}});
async function follow() {{
  for (;;) {{
    try {{
      const answer = await fetch("nu?" + seen, {{cache: "no-store"}});
      if (answer.status == 404) {{ document.getElementById("quiet").textContent = {over}; return; }}
      const now = await answer.json();
      if (now.number != seen) {{
        const other = now.name != document.getElementById("name").textContent;
        seen = now.number;
        document.getElementById("name").textContent = now.name;
        document.getElementById("page").innerHTML = now.page;
        const cursor = document.querySelector("i");
        if (cursor && (near || other)) cursor.scrollIntoView({{block: "center"}});
      }}
    }} catch (e) {{ await new Promise(r => setTimeout(r, 3000)); }}
  }}
}}
follow();
</script></html>"""


class Phone:
    def __init__(self, colours, language="sv", port=PORT):
        """colours: {"paper", "ink", "accent"} of the theme in use."""
        self.secret, self.colours, self.language, self.port = secrets.token_urlsafe(16), colours, language, port
        self.number, self.name, self.text, self.page, self.at = 1, "", "", None, 0
        self.change, self.server, self.guests = threading.Condition(), None, threading.Semaphore(GUESTS)

    def start(self):
        phone = self

        class Handler(BaseHTTPRequestHandler):
            timeout = 30
            protocol_version = "HTTP/1.1"
            server_version, sys_version = "KLART", ""

            def do_GET(self):
                phone.answer(self)

            def log_message(self, *_args):
                pass  # Nothing of who has looked is kept.

        class Server(ThreadingHTTPServer):
            daemon_threads, allow_reuse_address = True, True

            def verify_request(self, _request, client):
                return link.home(client[0])
        try:
            self.server = Server(("", self.port), Handler)
        except OSError:
            self.server = Server(("", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, name="klart-telefon", daemon=True).start()

    def stop(self):
        server, self.server = self.server, None
        with self.change:
            self.change.notify_all()
        if server:
            threading.Thread(target=lambda: (server.shutdown(), server.server_close()), daemon=True).start()

    def address(self):
        """What the phone is to open, or None when this computer is in no network of its own."""
        mine = own_address()
        return f"http://{mine}:{self.port}/{self.secret}/" if mine else None

    def show(self, page, name, text, at):
        with self.change:
            if (page, name, text, at) != (self.page, self.name, self.text, self.at):
                self.page, self.name, self.text, self.at = page, name, text, at
                self.number += 1
                self.change.notify_all()

    def answer(self, guest):
        start, rest = f"/{self.secret}/", ""
        allowed = secrets.compare_digest(guest.path[:len(start)].encode(), start.encode())
        rest = guest.path[len(start):]
        if not allowed or not self.server or not self.guests.acquire(blocking=False):
            return self.give(guest, 404, "text/plain", b"")
        try:
            if rest == "":
                nonce = secrets.token_urlsafe(12)
                shell = SHELL.format(language=self.language, nonce=nonce, over=json.dumps(T("Datorn visar inte längre sidan här.")), **self.colours)
                self.give(guest, 200, "text/html; charset=utf-8", shell.encode(),
                          f"default-src 'none'; connect-src 'self'; img-src 'self'; style-src 'nonce-{nonce}'; script-src 'nonce-{nonce}'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            elif rest.startswith("nu?") and rest[3:].isdigit():
                seen, end = int(rest[3:]), time.monotonic() + WAIT
                with self.change:
                    while self.server and self.number == seen and (left := end - time.monotonic()) > 0:
                        self.change.wait(left)
                    page, name, text, at, number = self.page, self.name, self.text, self.at, self.number
                if not self.server:
                    return self.give(guest, 404, "text/plain", b"")
                self.give(guest, 200, "application/json", json.dumps({"number": number, "name": name, "page": markup(page, text, at)}).encode())
            elif rest.startswith("bild/") and rest[5:].isdigit():
                found = notes.pictures(self.page, self.text) if self.page else []
                path = found[int(rest[5:])][1] if int(rest[5:]) < len(found) else None
                if path is None or path.stat().st_size > link.MOST_DATA:
                    return self.give(guest, 404, "text/plain", b"")
                self.give(guest, 200, mimetypes.guess_type(unquote(path.name))[0] or "application/octet-stream", path.read_bytes(), "default-src 'none'; style-src 'unsafe-inline'; sandbox")
            else:
                self.give(guest, 404, "text/plain", b"")
        except OSError:
            pass
        finally:
            self.guests.release()

    @staticmethod
    def give(guest, status, kind, data, policy="default-src 'none'"):
        guest.send_response(status)
        for name, value in (("Content-Type", kind), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer"),
                            ("X-Content-Type-Options", "nosniff"), ("Content-Security-Policy", policy)):
            guest.send_header(name, value)
        guest.end_headers()
        guest.wfile.write(data)


def own_address():
    """This computer's address in the home network. Nothing is sent to find it out."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        for target in ("192.168.255.255", "10.255.255.255", "172.16.255.255"):
            try:
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                probe.connect((target, 9))
                found = probe.getsockname()[0]
            except OSError:
                continue
            if link.home(found) and not found.startswith("127."):
                return found
    return None
