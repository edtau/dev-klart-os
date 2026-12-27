from pathlib import Path
import hashlib
import json
import subprocess
import runpy
import tempfile
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
C = runpy.run_path(str(ROOT / "scripts/cloud"))
V = runpy.run_path(str(ROOT / "scripts/viewer.py"))


class BrowserLab(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.disk = self.root / "disk.qcow2"
        self.iso = self.root / C["ISO"]
        self.iso.write_bytes(b"test")
        self.checksum = self.root / "SHA256SUMS"
        self.checksum.write_text(hashlib.sha256(b"test").hexdigest() + "  " + C["ISO"])

    def args(self, mode):
        return C["build_args"](mode, self.iso, self.disk, "/socket", "/control")

    def test_isolation(self):
        args = self.args("live")
        self.assertIn("-cdrom", args)
        self.assertNotIn("-drive", args)
        self.assertEqual(args[args.index("-vnc")+1], "unix:/socket")
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertEqual(args[args.index("-vga")+1], "std")

    def test_install_and_disk_boot(self):
        self.disk.touch()
        self.assertIn("-drive", self.args("install"))
        self.assertIn("-cdrom", self.args("install"))
        self.assertNotIn("-cdrom", self.args("disk"))
        self.assertIn("-drive", self.args("disk"))

    def test_refuse_link(self):
        self.disk.symlink_to(self.iso)
        with self.assertRaises(ValueError):
            self.args("disk")
        with self.assertRaises(ValueError):
            C["archive"](self.disk)

    def test_reset_preserves_data(self):
        self.disk.write_bytes(b"my notes")
        saved = C["archive"](self.disk)
        self.assertFalse(self.disk.exists())
        self.assertEqual(saved.read_bytes(), b"my notes")

    def test_hash_and_rejection(self):
        self.assertEqual(C["verify"](self.root), self.iso)
        self.iso.write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            C["verify"](self.root)

    def test_pinned_revision(self):
        (self.root / "run").write_text("50030605906")
        with self.assertRaises(ValueError):
            C["verify"](self.root)

    def test_withdrawn_build_not_reused(self):
        (self.root / "run").write_text("50071632066")
        with self.assertRaisesRegex(ValueError, "cloud-refresh"):
            C["verify"](self.root)

    def test_origin(self):
        expected = C["address"]({"CODESPACE_NAME":"sample"})
        self.assertEqual(expected,"https://sample-6080.app.github.dev")
        for value in (None, "null", "https://other.invalid", expected + ".invalid"):
            self.assertFalse(V["trusted_origin"](value,expected,6080))
        self.assertTrue(V["trusted_origin"](expected,expected,6080))

    def test_cloud_config(self):
        config = json.loads((ROOT / ".devcontainer/devcontainer.json").read_text())
        self.assertEqual(config["forwardPorts"], [6080])
        self.assertEqual(config["remoteUser"], "vscode")
        self.assertEqual(config["customizations"]["codespaces"]["repositories"][C["REPO"]]["permissions"],
                         {"actions": "read"})

    def test_artifact_selection(self):
        entries = [dict(databaseId=i, number=i, event=e, headSha="abc", conclusion="success")
                   for i, e in enumerate(["pull_request", "push", "workflow_dispatch"])]
        entries.insert(0, dict(databaseId=50071632066, event="push", number=8, conclusion="success"))
        entries[2]["headSha"] = "old"
        responses = ["abc", json.dumps(entries), "abc", "abc"]

        def download(cmd):
            self.assertEqual(cmd[3], "2")
            folder = Path(cmd[-1])
            folder.mkdir()
            (folder / C["ISO"]).write_bytes(b"test")
            (folder / "SHA256SUMS").write_bytes(self.checksum.read_bytes())
            (folder / "build.txt").write_text("git=abc\n")
            return subprocess.CompletedProcess(cmd, 0)

        get = C["get_artifact"]
        with patch.dict(get.__globals__, ROOT=self.root, STATE=self.root), \
                patch("subprocess.check_output", side_effect=responses), \
                patch("subprocess.run", side_effect=download) as fetch:
            self.assertEqual(get(), self.root / "image" / C["ISO"])
            self.assertEqual(get(), self.root / "image" / C["ISO"])
            self.assertEqual(fetch.call_count, 1)

    def test_a_run_without_an_iso_is_skipped_for_the_next(self):
        rows = [dict(databaseId=10, number=10, event="workflow_dispatch", headSha="abc", conclusion="failure"),
                dict(databaseId=9, number=9, event="push", headSha="abc", conclusion="success"),
                dict(databaseId=8, number=8, event="workflow_dispatch", headSha="abc", conclusion="success")]

        def download(cmd):
            if cmd[3] == "9":
                return subprocess.CompletedProcess(cmd, 1)  # "release not found"
            folder = Path(cmd[-1])
            folder.mkdir()
            (folder / C["ISO"]).write_bytes(b"test")
            (folder / "SHA256SUMS").write_bytes(self.checksum.read_bytes())
            (folder / "build.txt").write_text("git=abc\n")
            return subprocess.CompletedProcess(cmd, 0)

        get = C["get_artifact"]
        with patch.dict(get.__globals__, ROOT=self.root, STATE=self.root), \
                patch("subprocess.check_output", side_effect=["abc", json.dumps(rows), "abc"]), \
                patch("subprocess.run", side_effect=download) as fetch:
            self.assertEqual(get(), self.root / "image" / C["ISO"])
        self.assertEqual([c.args[0][3] for c in fetch.call_args_list], ["9", "8"])
        self.assertEqual((self.root / "image" / "run").read_text(), "8")
        # GitHub's own --status filter left out the started build with the ISO (bygge 273).
        self.assertNotIn('"--status"', (ROOT / "scripts/cloud").read_text())

    def test_stale_cache_is_preserved_but_never_started(self):
        image = self.root / "image"
        image.mkdir()
        (image / "build.txt").write_text("git=old")
        (image / C["ISO"]).write_bytes(b"test")
        (image / "SHA256SUMS").write_bytes(self.checksum.read_bytes())
        get = C["get_artifact"]
        rows = [dict(databaseId=1, number=1, event="push", headSha="old")]
        with patch.dict(get.__globals__, ROOT=self.root, STATE=self.root), \
                patch("subprocess.check_output", side_effect=["new", json.dumps(rows)]):
            with self.assertRaisesRegex(ValueError, "aktuell main"):
                get()
        self.assertEqual((image / C["ISO"]).read_bytes(), b"test")

    def test_codespaces_rejects_stale_local_override(self):
        (self.root / "dist").mkdir()
        (self.root / "dist" / C["ISO"]).touch()
        get = C["get_artifact"]
        with patch.dict(get.__globals__, ROOT=self.root), \
                patch.dict("os.environ", CODESPACE_NAME="lab"), \
                patch("subprocess.check_output", return_value="new"):
            with self.assertRaisesRegex(ValueError, "dist/"):
                get()

    def test_conflicting_build_ids(self):
        (self.root / "build.txt").write_text("git=one\ngit=two\n")
        self.assertFalse(C["matches"](self.root, "one"))

    def test_no_overwrite(self):
        self.disk.touch()
        cli = C["cli"]
        with patch.dict(cli.__globals__, STATE=self.root, DISK=self.disk), \
                patch("subprocess.run") as run:
            with self.assertRaises(FileExistsError):
                cli("install")
            run.assert_not_called()

    def test_failed_refresh_restores_cache(self):
        image = self.root / "image"
        image.mkdir()
        (image / "run").write_text("7")
        cli = C["cli"]
        with patch.dict(cli.__globals__, ROOT=self.root, STATE=self.root), \
                patch("subprocess.check_output", return_value="[]"):
            with self.assertRaises(ValueError):
                cli("refresh")
        self.assertEqual((image / "run").read_text(), "7")
