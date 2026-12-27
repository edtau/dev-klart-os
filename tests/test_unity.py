"""Unity in Program: Unity Hub from Unity's own apt repository, with its key pinned and apt kept from
taking anything else from there."""
import contextlib
import io
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import catalog  # noqa: E402

# Made for this test with gpg. EXPECTED is the pinned key. DISGUISED is OTHER with EXPECTED hung under
# it as a subkey, which anyone can do: gpg then finds the pinned fingerprint in a stranger's key.
FINGERPRINT = "C18018C8DE87E0495385BBFF67AA7C0F3C6A3788"
EXPECTED = b"""-----BEGIN PGP PUBLIC KEY BLOCK-----

mDMEZ3SFgBYJKwYBBAHaRw8BAQdAajM60adGfI/58YY06fPvfNr7wVMjce2A/Sc4
bCJs7AO0F1Byb3YgPHByb3ZAZXhhbXBsZS5vcmc+iJMEExYKADsWIQTBgBjI3ofg
SVOFu/9nqnwPPGo3iAUCZ3SFgAIbAwULCQgHAgIiAgYVCgkICwIEFgIDAQIeBwIX
gAAKCRBnqnwPPGo3iPgMAP4sddxBNY0cblY5X1SI3X61qQT2t5qKvQT8fT4VLLXP
QAD/VhMDAINxMx8Y8hvBi0cBDJ3VII2BPasowO9xDS9Lugs=
=bJop
-----END PGP PUBLIC KEY BLOCK-----
"""
OTHER = b"""-----BEGIN PGP PUBLIC KEY BLOCK-----

mDMEZ3SFgBYJKwYBBAHaRw8BAQdAuN0J5Zic11Bdt6/Zc4l8ssA1AtQjGjxl+Oss
9np6sSi0GUFubmFuIDxhbm5hbkBleGFtcGxlLm9yZz6IkwQTFgoAOxYhBCvx/ZGz
uOvHOGboyZJx/IYsX0ZzBQJndIWAAhsDBQsJCAcCAiICBhUKCQgLAgQWAgMBAh4H
AheAAAoJEJJx/IYsX0Zz0zABAIB59UVfLM6z+qBbODEKa8E8cJNf0/u9UrpFlb1C
ndz6AP9mrLDBa/qr4Qk8OfhmO6ptGlZmSXciFzdfdTk0iZ0oAQ==
=4lnO
-----END PGP PUBLIC KEY BLOCK-----
"""
DISGUISED = b"""-----BEGIN PGP PUBLIC KEY BLOCK-----

mDMEZ3SFgBYJKwYBBAHaRw8BAQdAuN0J5Zic11Bdt6/Zc4l8ssA1AtQjGjxl+Oss
9np6sSi0GUFubmFuIDxhbm5hbkBleGFtcGxlLm9yZz6IkwQTFgoAOxYhBCvx/ZGz
uOvHOGboyZJx/IYsX0ZzBQJndIWAAhsDBQsJCAcCAiICBhUKCQgLAgQWAgMBAh4H
AheAAAoJEJJx/IYsX0Zz0zABAIB59UVfLM6z+qBbODEKa8E8cJNf0/u9UrpFlb1C
ndz6AP9mrLDBa/qr4Qk8OfhmO6ptGlZmSXciFzdfdTk0iZ0oAbgzBGd0hYAWCSsG
AQQB2kcPAQEHQGozOtGnRnyP+fGGNOnz73za+8FTI3HtgP0nOGwibOwDiO8EGBYK
ACAWIQQr8f2Rs7jrxzhm6MmScfyGLF9GcwUCZ3SFgAIbAgCBCRCScfyGLF9Gc3Yg
BBkWCgAdFiEEwYAYyN6H4ElThbv/Z6p8DzxqN4gFAmd0hYAACgkQZ6p8DzxqN4jV
qwEA/s6OJZOjOiyUruHCuSA1r6OdcLbFijfWt9/59s4vWuwA/1kKjgz8uMAkCAlQ
38iRX6YcEYIfr8qdI3UXJmuW+L4A6DMA/0W3Bds4pBNuxwntJI0UoCIPP5ZoJMII
eQZZJwx5aOgOAP9AEY5VAyuNVOgYXeHRKZKtsd1anP4mnvOctKL8kZ6kBA==
=VasQ
-----END PGP PUBLIC KEY BLOCK-----
"""
OFFER = catalog.Offer("prov", "Prov", "code", "Prov.", "Test.", "prov", ("prov",), source=catalog.Source(
    "https://example.org/linux/repos/deb", "stable", "main", "https://example.org/key", FINGERPRINT))


class Offered(unittest.TestCase):
    def test_unity_comes_from_unitys_own_repository(self):
        offer = catalog.BY_KEY["unity"]
        self.assertEqual((offer.name, offer.category, offer.command, offer.packages),
                         ("Unity", "code", "unityhub", ("unityhub",)))
        self.assertRegex(offer.source.fingerprint, r"^[0-9A-F]{40}$")
        for address in (offer.source.uri, offer.source.key_url):
            self.assertTrue(address.startswith("https://hub.unity3d.com/linux/"), address)
        self.assertEqual(offer.source.host, "hub.unity3d.com")
        # The terminal goes through the same checked helper: plain apt does not know unityhub.
        self.assertEqual(catalog.install_command(offer), ["sudo", catalog.HELPER, "install", "unity"])

    def test_the_question_says_where_a_program_comes_from(self):
        self.assertEqual([catalog.BY_KEY[key].origin for key in ("unity", "godot", "gimp", "flutter")],
                         ["Unity", "Godot", "Debian", "Debian"])

    def test_the_installed_hub_is_under_programmera_and_can_be_removed(self):
        apps = [("unityhub.desktop", "Unity Hub", "The Official Unity Hub", "", "/opt/unityhub/unityhub")]
        rows = [r for r in catalog.entries(apps, lambda c: False) if "unity" in r.search]
        self.assertEqual([(r.name, r.category, r.text, r.installed, r.offer) for r in rows],
                         [("Unity Hub", "code", "Gör spel i 2D och 3D med Unity.", True, "unity")])

    def test_ci_installs_only_debians_packages_with_plain_apt(self):
        for name in ("store.yml", "desktop.yml"):
            text = (ROOT / ".github/workflows" / name).read_text()
            self.assertIn("for o in catalog.STORE if not o.source for p in o.packages", text, name)


class Repository(unittest.TestCase):
    def setUp(self):
        self.H = runpy.run_path(str(ROOT / "packaging/klart-program"))
        self.calls, self.seen = [], None
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "etc/apt/sources.list.d").mkdir(parents=True)

    def files(self):
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*") if p.is_file())

    def main(self, action, key=EXPECTED, code=0, updated=0, plan="Remv prov [1]\n", brings=""):
        def run(args, **kw):
            self.calls.append(args[-2:] if "remove" in args else args[-1:])
            return type("Done", (), {"returncode": updated, "stdout": plan})()

        def apt(args):
            self.calls.append(["APT", *args])
            self.seen = self.files()  # What apt had to go by.
            if brings:  # The package's own postinst and postrm.
                own = self.root / brings
                own.write_text(self.BROUGHT) if args[0] == "install" else own.unlink()
            return code, "E: Unable to locate package prov" if code else ""

        def get_key(url):
            self.calls.append(["KEY", url])
            if isinstance(key, Exception):
                raise key
            return key
        fake = type("Catalog", (), {"BY_KEY": {"prov": OFFER}, "STORE": (OFFER,)})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = self.H["main"]([action, "prov"], fake, run, apt, self.root, get_key=get_key)
        return result, catalog.progress_line(out.getvalue().splitlines()[-1])

    ADDED = ["etc/apt/keyrings/klart-prov.gpg", "etc/apt/preferences.d/klart-prov",
             "etc/apt/sources.list.d/klart-prov.sources"]

    @unittest.skipUnless(shutil.which("gpg"), "gpg is needed")
    def test_added_before_apt_and_gone_after_removal(self):
        self.assertEqual(self.main("install"), (0, ("done",)))
        self.assertEqual(self.calls, [["KEY", "https://example.org/key"], ["update"],
                                      ["APT", "install", "-y", "--no-remove", "prov"]])
        self.assertEqual((self.seen, self.files()), (self.ADDED, self.ADDED))
        for name in self.ADDED:
            self.assertEqual((self.root / name).stat().st_mode & 0o777, 0o644, name)
        address = (self.root / self.ADDED[2]).read_text()
        self.assertIn("\nURIs: https://example.org/linux/repos/deb\nSuites: stable\nComponents: main\n", address)
        self.assertIn("\nSigned-By: /etc/apt/keyrings/klart-prov.gpg\n", address)
        rule = (self.root / self.ADDED[1]).read_text()
        self.assertIn('Package: *\nPin: origin "example.org"\nPin-Priority: -1\n', rule)
        self.assertIn('Package: prov\nPin: origin "example.org"\nPin-Priority: 500\n', rule)
        self.assertEqual(self.main("remove"), (0, ("done",)))
        self.assertEqual(self.files(), [])

    BROUGHT = ("Types: deb\nURIs: https://example.org/linux/repos/deb\nSuites: stable\nComponents: main\n"
               "Signed-By: /usr/share/keyrings/prov.gpg\n")

    @unittest.skipUnless(shutil.which("gpg"), "gpg is needed")
    def test_a_package_that_brings_its_own_address_leaves_one(self):
        # As Unity Hub 4 does. With both, apt stops for every program: "Conflicting values set for
        # option Signed-By". KLART's rule stays, so apt still takes nothing else from there.
        brings = "etc/apt/sources.list.d/prov.sources"
        for code in (0, 100):
            with self.subTest(code=code):
                self.main("install", code=code, brings=brings)
                self.assertEqual(self.files(), ["etc/apt/preferences.d/klart-prov"] * (not code) + [brings])
        self.main("install", brings=brings)
        self.assertEqual(self.main("remove", brings=brings)[0], 0)
        self.assertEqual(self.files(), [])

    @unittest.skipUnless(shutil.which("gpg"), "gpg is needed")
    def test_only_the_pinned_key_is_trusted(self):
        for name, key in (("another key", OTHER), ("the pinned key under a stranger's", DISGUISED),
                          ("a web page", b"<html>404</html>"), ("nothing", b"")):
            with self.subTest(name):
                self.calls = []
                self.assertEqual(self.main("install", key), (1, ("failed", self.H["BADKEY"])))
                self.assertEqual(self.files(), [])
                self.assertEqual(self.calls, [["KEY", "https://example.org/key"]])  # apt never ran.

    @unittest.skipUnless(shutil.which("gpg"), "gpg is needed")
    def test_other_keys_beside_the_pinned_one_are_left_out(self):
        self.assertEqual(self.main("install", EXPECTED + OTHER)[0], 0)
        listing = subprocess.run(["gpg", "--with-colons", "--show-keys", str(self.root / self.ADDED[0])],
                                 capture_output=True, text=True, check=True).stdout
        self.assertEqual(self.H["primary_keys"](listing), [FINGERPRINT])

    @unittest.skipUnless(shutil.which("gpg"), "gpg is needed")
    def test_a_failed_install_leaves_apt_as_it_was(self):
        # The key came, so the network works: apt's own words, not a question about the network.
        self.assertEqual(self.main("install", code=100, updated=100),
                         (1, ("failed", "E: Unable to locate package prov")))
        self.assertEqual(self.files(), [])

    def test_without_network(self):
        self.assertEqual(self.main("install", urllib.error.URLError("no route")), (1, ("failed", self.H["OFFLINE"])))
        self.assertEqual(self.files(), [])

    def test_a_repository_the_person_added_is_used_and_kept(self):
        # Two keys for one address stop apt completely, for every program on the computer.
        for name, text in (("unityhub.sources", "Types: deb\nURIs: https://example.org/linux/repos/deb\n"),
                           ("unityhub.list", "deb [arch=amd64] https://example.org/linux/repos/deb stable main\n")):
            with self.subTest(name):
                own = self.root / "etc/apt/sources.list.d" / name
                own.write_text(text)
                self.calls = []
                self.assertEqual(self.main("install")[0], 0)
                self.assertEqual(self.calls[0], ["update"])  # No key fetched.
                self.assertEqual(self.main("remove")[0], 0)
                self.assertEqual(self.files(), [f"etc/apt/sources.list.d/{name}"])
                own.unlink()

    def test_a_repository_that_is_switched_off_does_not_count(self):
        (self.root / "etc/apt/sources.list").write_text("# deb https://example.org/linux/repos/deb stable main\n")
        self.assertFalse(self.H["source_known"](OFFER, self.root))

    def test_a_stopped_removal_keeps_the_repository(self):
        self.H["place_source"](OFFER, b"key", self.root)
        self.assertEqual(self.main("remove", plan="Remv prov [1]\nRemv libreoffice-writer [1]\n")[0], 1)
        self.assertEqual(self.files(), self.ADDED)

    def test_programs_from_debian_add_nothing(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.H["main"](["install", "gimp"], catalog, lambda *a, **k: type("Done", (), {"returncode": 0})(),
                           lambda args: (0, ""), self.root, get_key=lambda url: self.fail("no key is needed"))
        self.assertEqual(self.files(), [])

    def test_the_helpers_words_are_translated(self):
        import lang
        lang.use("en")
        try:
            self.assertEqual(catalog.helper_text(self.H["BADKEY"]),
                             "The signing key is not the expected one. Nothing was installed.")
        finally:
            lang.use("sv")


if __name__ == "__main__":
    unittest.main()
