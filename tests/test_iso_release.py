"""Exercise the actual split / join scripts without repository credentials."""
import hashlib
import os
from pathlib import Path
import re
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
    for arg in "$@"; do if test -f "$arg" && [[ $arg != */notes ]]; then cp "$arg" "$STORE/"; fi; done ;;
  'release download')
    test "$3" = iso-18
    dir=""; prev=""
    for arg in "$@"; do if [[ $prev == --dir ]]; then dir=$arg; fi; prev=$arg; done
    cp "$STORE"/* "$dir/" ;;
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
        (self.root/"docs").mkdir()
        (self.root/"docs/HISTORIK.md").write_text(
            "# Nytt\n\nNyast först.\n\n## Alfa 2\n\n**Filer**\n\n- Dra och släpp\n\n## Alfa 1\n\n- Det gamla\n")

    def publish(self, limit=None):
        if limit:
            self.env["KLART_ASSET_LIMIT"] = str(limit)
        self.script("publish-iso").check_returncode()
        return sorted(p.name for p in (self.root/"release").iterdir())

    def script(self, name, *args):
        # Captured: a deliberate checksum failure must not look like a real one in the CI log.
        return subprocess.run(["bash", ROOT/"scripts"/name, *args], cwd=self.root, env=self.env, capture_output=True)

    def test_one_file_when_it_fits(self):
        self.assertIn(ISO, self.publish())
        self.assertNotIn(ISO + ".001", sorted(p.name for p in (self.root/"release").iterdir()))
        notes = (self.root/"summary").read_text()
        self.assertNotIn(".001", notes)
        self.script("fetch-iso", "100", "18", "new").check_returncode()
        self.assertEqual((self.root/"new"/ISO).read_bytes(), self.data)

    def test_the_notes_say_what_is_new(self):
        self.publish()
        notes = (self.root/"summary").read_text()
        self.assertIn("## Nytt i Alfa 2\n\n**Filer**\n\n- Dra och släpp\n\n## Hämta", notes)
        self.assertNotIn("Det gamla", notes)
        self.assertNotIn("Privat", notes)

    def test_no_release_without_news(self):
        (self.root/"docs/HISTORIK.md").write_text("# Nytt\n\n## Alfa 2\n")
        self.assertNotEqual(self.script("publish-iso").returncode, 0)
        self.assertFalse((self.root/"release").exists())

    def test_the_history_is_for_this_version(self):
        """A new Alfa needs its own section, and a link relative to docs/ leads nowhere in a release."""
        parts = re.split(r"^## ", (ROOT/"docs/HISTORIK.md").read_text(), flags=re.M)
        alpha = re.search(r"~alpha(\d+)", (ROOT/"packaging/VERSION").read_text())
        if alpha:
            self.assertEqual(parts[1].splitlines()[0], "Alfa " + alpha[1])
        self.assertNotRegex(parts[1], r"\]\((?!https://)")

    def test_two_parts_when_it_is_too_big(self):
        names = self.publish(limit=len(self.data) - 1)
        self.assertIn(ISO + ".001", names)
        self.assertIn(ISO + ".002", names)
        self.assertNotIn(ISO, names)
        self.assertIn(f"cat {ISO}.001 {ISO}.002 > {ISO}", (self.root/"summary").read_text())

    def test_roundtrip(self):
        self.publish(limit=len(self.data) - 1)
        self.script("fetch-iso", "100", "18", "new").check_returncode()
        self.assertEqual((self.root/"new"/ISO).read_bytes(), self.data)
        self.assertNotEqual(self.script("fetch-iso", "100", "18", "new").returncode, 0)
        self.assertNotEqual(self.script("fetch-iso", "100", "19", "other").returncode, 0)

    def test_reject_corruption_and_wrong_revision(self):
        self.publish(limit=len(self.data) - 1)
        (self.root/"release"/(ISO+".002")).write_bytes(b"broken")
        self.assertNotEqual(self.script("fetch-iso", "100", "18", "bad").returncode, 0)
        self.env["GITHUB_SHA"] = "b"*40
        self.assertNotEqual(self.script("publish-iso").returncode, 0)


class Older(TestCase):
    """The ISO:s that the update is tried from (.github/workflows/apply.yml)."""

    def older(self, back):
        with tempfile.TemporaryDirectory() as tmp:
            gh = Path(tmp) / "gh"  # 358 published its ISO and then failed; 7 never became a release.
            gh.write_text("""#!/bin/bash
case "$2" in
  *releases*) printf '%s\\n' 356 364 99 359 358 ;;
  *runs*) printf '%s\\n' '364 10' '361 9' '359 8' '356 6' '7 5' '99 4' ;;
  *) exit 2 ;;
esac
""")
            gh.chmod(0o755)
            return subprocess.run(["bash", ROOT / "scripts/older-iso", str(back)], capture_output=True, text=True,
                                  env={**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}"})

    def test_the_ones_before_the_newest(self):
        self.assertEqual([self.older(n).stdout for n in (1, 2, 3)],
                         ["run=8\nnumber=359\n", "run=6\nnumber=356\n", "run=4\nnumber=99\n"])

    def test_none_that_old(self):
        for back in (4, 0, "x"):
            answer = self.older(back)
            self.assertNotEqual(answer.returncode, 0)
            self.assertEqual(answer.stdout, "")


class Channel(TestCase):
    """GitHub answered 500 while a file was replaced, and the channel stood without its package."""

    def send(self, failures):
        text = (ROOT / "scripts/publish-channel").read_text()
        part = text[text.index("put() {"):text.index("gh release edit")]
        with tempfile.TemporaryDirectory() as tmp:
            work, there = Path(tmp), Path(tmp) / "there"
            (work / "feed").mkdir()
            there.mkdir()
            for name in ("klart-desktop.deb", "Packages", "Packages.gz", "klart.gpg", "InRelease"):
                (work / "feed" / name).write_text("new")
                (there / name).write_text("old")
            (work / "left").write_text(str(failures))
            gh = work / "gh"  # As the real one: the old file goes first, and then the answer may be 500.
            gh.write_text(f"""#!/bin/bash
file="${{!#}}"; rm -f {there}/"$(basename "$file")"
left=$(cat {work}/left)
if (( left > 0 )); then echo $(( left - 1 )) > {work}/left; echo "HTTP 500" >&2; exit 1; fi
cp "$file" {there}/; basename "$file" >> {work}/order
""")
            gh.chmod(0o755)
            done = subprocess.run(["bash", "-euo", "pipefail", "-c", part], capture_output=True, text=True, env={
                "PATH": f"{tmp}:/usr/bin:/bin", "tag": "uppdatering", "GITHUB_REPOSITORY": "a/b", "work": tmp, "new": "",
                "KLART_RETRY_SECONDS": "0"})
            order = (work / "order").read_text().split() if (work / "order").exists() else []
            return done.returncode, order, {f.name: f.read_text() for f in there.iterdir()}

    def test_every_file_arrives_although_github_fails(self):
        for failures in (0, 1, 4):
            code, order, there = self.send(failures)
            self.assertEqual(code, 0)
            self.assertEqual(order[0], "klart-desktop.deb")
            self.assertEqual(order[-1], "InRelease")  # The signed index last.
            self.assertEqual((len(there), set(there.values())), (5, {"new"}))

    def ollama(self, built, there):
        """Which klart-ollama goes into the index, and whether it is sent."""
        text = (ROOT / "scripts/publish-channel").read_text()
        part = text[text.index('mkdir "$work/there"'):text.index("bash scripts/publish-apt")]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name, body in (("gh", 'test -n "$THERE" && echo "$THERE" > "${!#}/klart-ollama.deb"'), ("dpkg-deb", 'cat "$2"')):
                (work / name).write_text("#!/bin/bash\n" + body + "\n")
                (work / name).chmod(0o755)
            (work / "built.deb").write_text(built or "")
            done = subprocess.run(["bash", "-euo", "pipefail", "-c", part + 'echo "${ollama:+$(cat "$ollama")} ${ollama##*/} new=$new"'],
                                  capture_output=True, text=True, check=True, env={
                "PATH": f"{tmp}:/usr/bin:/bin", "tag": "uppdatering", "GITHUB_REPOSITORY": "a/b", "work": tmp, "THERE": there,
                "ollama": str(work / "built.deb") if built else ""})
            return done.stdout.strip()

    def test_ollama_is_only_sent_when_it_has_another_version(self):
        self.assertEqual(self.ollama("2", ""), "2 built.deb new=klart-ollama.deb")
        self.assertEqual(self.ollama("2", "1"), "2 built.deb new=klart-ollama.deb")
        self.assertEqual(self.ollama("2", "2"), "2 klart-ollama.deb new=")  # The file that is there, byte for byte.
        self.assertEqual(self.ollama("", "2"), "2 klart-ollama.deb new=")   # The weekly signature.
        self.assertEqual(self.ollama("", ""), "new=")

    def test_a_github_that_is_down_is_said(self):
        code, order, _there = self.send(99)
        self.assertNotEqual(code, 0)
        self.assertEqual(order, [])
