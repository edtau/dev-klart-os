"""Exercise the actual split / join scripts without repository credentials."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
ISO = "klart-os-trixie-amd64.iso"


class Release(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(PATH=str(self.root) + ":" + os.defpath, GITHUB_RUN_NUMBER="18",
                        GITHUB_RUN_ID="100", GITHUB_REF="refs/heads/main", GITHUB_SHA="a"*40,
                        GITHUB_REPOSITORY="edtau/dev-klart-os", GITHUB_SERVER_URL="https://github.com",
                        GITHUB_STEP_SUMMARY=str(self.root/"summary"), STORE=str(self.root/"release"))
        gh = self.root / "gh"
        gh.write_text("""#!/bin/bash
set -eu
case "$1 $2" in
  'api repos/edtau/dev-klart-os/commits/main') echo "$GITHUB_SHA" ;;
  'api repos/edtau/dev-klart-os/actions/runs/100') echo ".github/workflows/live.yml main success 18 $GITHUB_SHA push" ;;
  'release create')
    test "$3" = iso-18
    mkdir "$STORE"
    cp "${@: -6}" "$STORE/" ;;
  'release download')
    test "$3" = iso-18
    cp "$STORE"/* "$7/" ;;
  *) exit 2 ;;
esac
""")
        gh.chmod(0o755)
        (self.root/"packaging").mkdir()
        (self.root/"packaging/VERSION").write_text("0.5")
        d = self.root / "dist"
        d.mkdir()
        self.data = bytes(range(255))*13
        (d/ISO).write_bytes(self.data)
        (d/"SHA256SUMS").write_text(hashlib.sha256(self.data).hexdigest()+"  "+ISO+"\n")
        (d/"build.txt").write_text("git=" + self.env["GITHUB_SHA"] + "\n")
        (d/"packages.status").write_text("test")
        (d/"licenses.md").write_text("# Licenser")
        self.script("publish-iso").check_returncode()

    def script(self, name, *args):
        # Captured: a deliberate checksum failure must not look like a real one in the CI log.
        return subprocess.run(["bash", ROOT/"scripts"/name, *args], cwd=self.root, env=self.env, capture_output=True)

    def test_roundtrip(self):
        self.script("fetch-iso", "100", "18", "new").check_returncode()
        self.assertEqual((self.root/"new"/ISO).read_bytes(), self.data)
        self.assertNotEqual(self.script("fetch-iso", "100", "18", "new").returncode, 0)
        self.assertNotEqual(self.script("fetch-iso", "100", "19", "other").returncode, 0)

    def test_reject_corruption_and_wrong_revision(self):
        (self.root/"release"/(ISO+".002")).write_bytes(b"broken")
        self.assertNotEqual(self.script("fetch-iso", "100", "18", "bad").returncode, 0)
        self.env["GITHUB_SHA"] = "b"*40
        self.assertNotEqual(self.script("publish-iso").returncode, 0)
