from pathlib import Path
import tempfile
import runpy
from unittest import TestCase
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
UP = runpy.run_path(str(ROOT / "packaging/klart-update"))
HW = runpy.run_path(str(ROOT / "packaging/klart-hardware"))


class Updates(TestCase):
    def test_limit_key_and_validity(self):
        for url in ("file:///tmp/test", "https://example.org/stable/"):
            source = UP["source_text"](url, "A"*40)
            self.assertIn("Signed-By: /etc/apt/keyrings/klart.gpg " + "A"*40, source)
            self.assertIn("Check-Valid-Until: yes", source)
            self.assertNotIn("Trusted: yes", source)

    def test_reject_unsafe_configuration(self):
        for url in ("http://example.org", "file://server/path", "https://x/\nTrusted: yes", "bad"):
            with self.assertRaises(ValueError):
                UP["source_text"](url, "A"*40)
        with self.assertRaises(ValueError):
            UP["source_text"]("https://example.org", "ABC")

    def test_paused_or_missing_source_does_no_work(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            cmd = Mock()
            with patch.dict(UP["apply"].__globals__, PAUSED=folder/"paused", SOURCE=folder/"no", run=cmd):
                with self.assertRaises(ValueError):
                    UP["apply"]()
                (folder/"paused").touch()
                with self.assertRaises(ValueError):
                    UP["apply"]()
                cmd.assert_not_called()

    def test_read_only_hardware_summary(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            self.assertEqual(HW["report"](root)["Anslutna skärmar"], 0)
            for name in ("net/lo","net/private-name","drm/card0","drm/card0-DP-1","bluetooth/hci0"):
                (root/"class"/name).mkdir(parents=True)
            (root/"class/drm/card0-DP-1/status").write_text("connected\n")
            data = HW["report"](root)
            self.assertEqual(data["Anslutna skärmar"], 1)
            self.assertEqual(data["Nätverksgränssnitt utom loopback"], 1)
            self.assertEqual(data["Bluetooth-styrenheter"], 1)
            self.assertNotIn("private-name", str(data))


import http.server  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import threading  # noqa: E402
import urllib.error  # noqa: E402

FILES = {"InRelease": b"signed", "Packages": b"Package: klart-desktop\n", "Packages.gz": b"gz",
         "klart.gpg": b"key", "klart-desktop.deb": b"deb" * 100}


def release(api, repo="edtau/dev-klart-os", files=FILES, extra=()):
    assets = [{"name": n, "url": f"{api}/repos/{repo}/releases/assets/{i}", "size": len(d)}
              for i, (n, d) in enumerate(files.items(), 1)]
    return {"assets": assets + list(extra)}


class FakeOpener:
    """Answers like GitHub's API. Records every request so headers can be checked."""

    def __init__(self, api, body, files=FILES, status=200):
        self.api, self.body, self.files, self.status, self.seen = api, body, files, status, []

    def open(self, req, timeout):
        self.seen.append(req)
        if self.status != 200:
            raise urllib.error.HTTPError(req.full_url, self.status, "nej", {}, None)
        if req.full_url.endswith("/releases/tags/uppdatering"):
            return io.BytesIO(json.dumps(self.body).encode())
        index = int(req.full_url.rsplit("/", 1)[1]) - 1
        return io.BytesIO(list(self.files.values())[index])


class Channel(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.feed = Path(self.tmp.name) / "cache/feed"
        self.settings = UP["github_settings"]("edtau/dev-klart-os")

    def tearDown(self):
        self.tmp.cleanup()

    def test_settings_and_token_are_validated(self):
        self.assertEqual(self.settings, {"repo": "edtau/dev-klart-os", "api": "https://api.github.com", "tag": "uppdatering"})
        for repo in ("edtau", "edtau/../x", "a/b/c", "edtau/dev klart", "-/x\n"):
            with self.assertRaises(ValueError, msg=repo):
                UP["github_settings"](repo)
        for api in ("http://api.github.com", "https://evil.example/path", "file:///etc", "http://10.0.0.1:80"):
            with self.assertRaises(ValueError, msg=api):
                UP["github_settings"]("edtau/x", api)
        UP["github_settings"]("edtau/x", "http://127.0.0.1:8080")
        self.assertEqual(UP["valid_token"]("github_pat_" + "A1b" * 10 + "\n"), "github_pat_" + "A1b" * 10)
        for bad in ("kort", "ghp_" + "x" * 30 + " rm", "ghp_" + "x" * 30 + "\nTrusted: yes"):
            with self.assertRaises(ValueError):
                UP["valid_token"](bad)

    def test_private_fetch_sends_token_and_takes_only_channel_files(self):
        api = self.settings["api"]
        foreign = [{"name": "klart-desktop.deb", "url": "https://evil.example/x", "size": 1},
                   {"name": "../../etc/passwd", "url": f"{api}/repos/edtau/dev-klart-os/releases/assets/9", "size": 1}]
        opener = FakeOpener(api, release(api, extra=foreign))
        names = UP["fetch"](self.settings, "ghp_" + "x" * 36, self.feed, opener)
        self.assertEqual(names, sorted(FILES))
        self.assertEqual({p.name: p.read_bytes() for p in self.feed.iterdir()}, FILES)
        self.assertFalse((Path(self.tmp.name) / "etc").exists())
        for req in opener.seen:
            self.assertEqual(req.unredirected_hdrs.get("Authorization"), "Bearer ghp_" + "x" * 36)
            self.assertNotIn("Authorization", req.headers)
            self.assertTrue(req.full_url.startswith(api + "/repos/edtau/dev-klart-os/"))
        self.assertEqual({r.get_header("Accept") for r in opener.seen[1:]}, {"application/octet-stream"})

    def test_public_fetch_has_no_token(self):
        opener = FakeOpener(self.settings["api"], release(self.settings["api"]))
        UP["fetch"](self.settings, None, self.feed, opener)
        self.assertTrue(all("Authorization" not in r.unredirected_hdrs for r in opener.seen))

    def test_failures_keep_the_previous_feed(self):
        api = self.settings["api"]
        UP["fetch"](self.settings, None, self.feed, FakeOpener(api, release(api)))
        before = {p.name: p.read_bytes() for p in self.feed.iterdir()}
        short = dict(FILES, **{"klart-desktop.deb": b"de"})
        with self.assertRaisesRegex(ValueError, "ofullständig"):
            UP["fetch"](self.settings, None, self.feed, FakeOpener(api, release(api), files=short))
        longer = dict(FILES, **{"klart-desktop.deb": b"deb" * 200})
        with self.assertRaisesRegex(ValueError, "större"):
            UP["fetch"](self.settings, None, self.feed, FakeOpener(api, release(api), files=longer))
        without = {k: v for k, v in FILES.items() if k != "InRelease"}
        with self.assertRaisesRegex(ValueError, "saknar InRelease"):
            UP["fetch"](self.settings, None, self.feed, FakeOpener(api, release(api, files=without)))
        with self.assertRaisesRegex(ValueError, "404"):
            UP["fetch"](self.settings, None, self.feed, FakeOpener(api, {}, status=404))
        self.assertEqual({p.name: p.read_bytes() for p in self.feed.iterdir()}, before)
        self.assertEqual(sorted(p.name for p in self.feed.parent.iterdir()), ["feed"])

    def test_token_never_follows_a_redirect_to_another_host(self):
        heard = {}

        class Storage(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                heard[self.path] = self.headers.get("Authorization")
                self.send_response(200)
                self.end_headers()
                self.wfile.write(FILES[self.path.strip("/")])

            def log_message(self, *a):
                pass

        storage = http.server.ThreadingHTTPServer(("127.0.0.2", 0), Storage)
        port = storage.server_address[1]

        class Api(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                heard["api" + self.path] = self.headers.get("Authorization")
                if self.path.endswith("/releases/tags/uppdatering"):
                    body = json.dumps(release(api)).encode()
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(body)
                    return
                name = list(FILES)[int(self.path.rsplit("/", 1)[1]) - 1]
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.2:{port}/{name}")
                self.end_headers()

            def log_message(self, *a):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api)
        api = f"http://127.0.0.1:{server.server_address[1]}"
        for s in (storage, server):
            threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            settings = UP["github_settings"]("edtau/dev-klart-os", api)
            UP["fetch"](settings, "ghp_" + "y" * 36, self.feed)
        finally:
            for s in (storage, server):
                s.shutdown()
                s.server_close()
        self.assertEqual({p.name: p.read_bytes() for p in self.feed.iterdir()}, FILES)
        self.assertTrue(all(v == "Bearer ghp_" + "y" * 36 for k, v in heard.items() if k.startswith("api")))
        stored = {k: v for k, v in heard.items() if not k.startswith("api")}
        self.assertEqual(len(stored), len(FILES))
        self.assertEqual(set(stored.values()), {None})


class BuildNumbers(TestCase):
    """Every build on main is newer than the one before, so klart-update takes it."""

    def test_versions_rise_with_the_build_and_the_next_alfa(self):
        import subprocess
        chain = ["0.5.0~alpha20", "0.5.0~alpha20+b263", "0.5.0~alpha20+b264", "0.5.0~alpha20+b264+vm1", "0.5.0~alpha21"]
        for older, newer in zip(chain, chain[1:]):
            self.assertEqual(subprocess.call(["dpkg", "--compare-versions", newer, "gt", older]), 0, (newer, older))

    def test_the_build_gives_the_package_its_number(self):
        build = (ROOT / "scripts/build").read_text()
        self.assertIn('if [[ ${KLART_BUILD:-} =~ ^[0-9]+$ ]]; then version="$version+b$KLART_BUILD"; fi', build)
        self.assertIn('--version "$version"', build)
        self.assertIn('echo "klart-desktop=$version" >> /out/build.txt', build)
        self.assertIn("KLART_BUILD: ${{ github.run_number }}", (ROOT / ".github/workflows/live.yml").read_text())
        self.assertIn('-e KLART_BUILD="$${KLART_BUILD:-}"', (ROOT / "Makefile").read_text())
        self.assertIn("s/^klart-desktop=//p", (ROOT / "tests/recovery-media.sh").read_text())

    def test_apt_reads_the_package_in_its_sandbox(self):
        code = (ROOT / "packaging/klart-update").read_text()
        self.assertIn("os.chmod(work, 0o755)", code)
        self.assertLess(code.index("os.chmod(work, 0o755)"), code.index('"download",package'))
        # klart-update is in /usr/sbin: the documented status command works for anyone.
        self.assertNotIn("\nklart-update status\n", (ROOT / "docs/UPPDATERING.md").read_text())

    def test_apt_waits_for_debians_own_updates(self):
        self.assertEqual((ROOT / "packaging/klart-update").read_text().count('"DPkg::Lock::Timeout=120"'), 2)

    def test_settings_shows_the_build(self):
        import sys
        sys.path.insert(0, str(ROOT / "desktop"))
        import lang
        try:
            import settingspage
        except (ImportError, ValueError):
            self.skipTest("GTK 3 is not installed here")
        lang.use("sv")
        with patch("health._run", return_value="0.5.0~alpha20+b264\n"):
            self.assertEqual(settingspage.version(), "0.5 · Alfa 20 · bygge 264")
        with patch("health._run", return_value="0.5.0~alpha20"):
            self.assertEqual(settingspage.version(), "0.5 · Alfa 20")


class Ollama(TestCase):
    """Ollama came only with a new ISO, while the models it has to run are fetched from a store that moves on."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name)
        self.said, self.ran = [], []
        self.parts = {"installed": Mock(return_value="0.40.21-1klart"), "candidate": Mock(return_value="0.41.0-1klart"),
                      "at_work": Mock(return_value=False), "fetch_ollama": Mock(), "token_text": Mock(return_value=None),
                      "take": Mock(return_value=("deb", ["apt-get", "install"])), "repack": Mock(), "answers": Mock(),
                      "ollama_back": Mock(), "let_go": Mock(), "run": Mock(), "STATE": self.state, "FEED": self.state,
                      "OLLAMA_SKIPPED": self.state / "skipped", "PAUSED": self.state / "paused", "OLLAMA_ROOM": 0,
                      "print": lambda *words: self.said.append(" ".join(map(str, words)))}

    def go(self, there="installed", **parts):
        self.parts.update(parts)
        with patch.dict(UP["ollama"].__globals__, self.parts), patch.object(UP["sp"], "run", Mock(return_value=Mock(stdout=there))):
            UP["ollama"]([], {"repo": "a/b"})

    def test_a_newer_one_is_fetched_tried_and_told(self):
        self.go()
        self.parts["fetch_ollama"].assert_called_once()
        self.parts["answers"].assert_called_once_with("0.41.0-1klart")
        self.parts["let_go"].assert_called_once()
        self.assertEqual(self.said, ["Ollama uppdaterad till 0.41.0-1klart"])

    def test_nothing_is_fetched_without_need(self):
        for parts in ({"there": ""}, {"candidate": Mock(return_value=None)}, {"at_work": Mock(return_value=True)}, {"OLLAMA_ROOM": 2**80}):
            self.setUp()
            self.go(**parts)
            self.parts["fetch_ollama"].assert_not_called()
            self.parts["run"].assert_not_called()

    def test_a_question_asked_while_it_was_fetched_is_answered(self):
        self.go(at_work=Mock(side_effect=[False, True]))
        self.parts["run"].assert_not_called()

    def test_a_bad_one_goes_back_and_the_desktop_is_not_paused(self):
        with self.assertRaises(RuntimeError):
            self.go(answers=Mock(side_effect=RuntimeError("nej")))
        self.parts["ollama_back"].assert_called_once_with("0.41.0-1klart")
        self.assertFalse((self.state / "paused").exists())
        (self.state / "skipped").write_text("0.41.0-1klart")
        self.parts["fetch_ollama"].reset_mock()
        self.go()
        self.parts["fetch_ollama"].assert_not_called()
        self.go(candidate=Mock(return_value="0.41.1-1klart"), answers=Mock())
        self.parts["fetch_ollama"].assert_called_once()

    def test_the_large_package_is_not_fetched_with_the_others(self):
        settings = UP["github_settings"]("edtau/dev-klart-os")
        files = dict(FILES, **{"klart-ollama.deb": b"ollama" * 9})
        feed = self.state / "cache/feed"
        opener = FakeOpener(settings["api"], release(settings["api"], files=files), files=files)
        self.assertEqual(UP["fetch"](settings, None, feed, opener), sorted(FILES))
        self.assertFalse((feed / "klart-ollama.deb").exists())
        UP["fetch_ollama"](settings, None, feed, opener)
        self.assertEqual((feed / "klart-ollama.deb").read_bytes(), b"ollama" * 9)
        with self.assertRaisesRegex(ValueError, "klart-ollama.deb"):
            UP["fetch_ollama"](settings, None, feed, FakeOpener(settings["api"], release(settings["api"])))

    def test_at_work_is_a_connection_or_a_model_in_memory(self):
        table = self.state / "tcp"
        head = "  sl  local_address rem_address   st\n"
        for rows, models, busy in (("", [], False), ("", [{"name": "x"}], True),
                                   ("   0: 0100007F:2CAA 00000000:0000 0A 0\n", [], False),
                                   ("   1: 0100007F:2CAA 0100007F:9C40 01 0\n", [], True),
                                   ("   1: 0100007F:9C40 0100007F:2CAA 06 0\n", [], False)):
            table.write_text(head + rows)
            with patch.dict(UP["at_work"].__globals__, local=lambda port, path: {"models": models}):
                self.assertEqual(UP["at_work"](table=table), busy, rows)

    def test_only_the_replaced_server_is_let_go(self):
        for pid, program, words in ((10, UP["OLLAMA_PROGRAM"] + ".dpkg-tmp (deleted)", b"ollama\0serve\0"), (11, UP["OLLAMA_PROGRAM"], b"ollama\0run\0x\0"),
                                    (12, "/opt/other/ollama", b"ollama\0serve\0")):
            (self.state / str(pid)).mkdir()
            (self.state / str(pid) / "exe").symlink_to(program)
            (self.state / str(pid) / "cmdline").write_bytes(words)
        with patch.object(UP["os"], "kill") as kill:
            UP["let_go"](self.state)
        kill.assert_called_once_with(10, 9)
