"""A small stand-in for GitHub's release API, for the disposable recovery test.

Serves one release, "uppdatering", from a folder. Like a private repository it
answers 404 without the right token, unless the file PUBLIC exists next to the
folder. Asset downloads redirect to a second port, as GitHub does, and that
port refuses any request that carries a token.
"""
import http.server
import json
from pathlib import Path
import sys
import threading

feed, port, token = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
api = f"http://127.0.0.1:{port}"
storage_port = port + 1
public = feed.parent / "PUBLIC"
leaks = feed.parent / "LEAKED"


def assets():
    return sorted(p for p in feed.iterdir() if p.is_file())


class Api(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if not public.exists() and self.headers.get("Authorization") != f"Bearer {token}":
            return self.reply(404, b'{"message": "Not Found"}')
        base = "/repos/edtau/dev-klart-os/releases/"
        if self.path == base + "tags/uppdatering":
            body = {"assets": [{"name": p.name, "size": p.stat().st_size, "url": f"{api}{base}assets/{i}"}
                               for i, p in enumerate(assets(), 1)]}
            return self.reply(200, json.dumps(body).encode())
        if self.path.startswith(base + "assets/") and self.headers.get("Accept") == "application/octet-stream":
            name = assets()[int(self.path.rsplit("/", 1)[1]) - 1].name
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{storage_port}/{name}")
            self.end_headers()
            return
        self.reply(404, b"{}")

    def reply(self, code, body):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class Storage(Api):
    def do_GET(self):
        if self.headers.get("Authorization"):
            leaks.touch()
            return self.reply(400, b"token sent to storage")
        self.reply(200, (feed / self.path.strip("/")).read_bytes())


servers = [http.server.ThreadingHTTPServer(("127.0.0.1", p), h) for p, h in ((port, Api), (storage_port, Storage))]
for server in servers[1:]:
    threading.Thread(target=server.serve_forever, daemon=True).start()
servers[0].serve_forever()
