"""AppArmor skips the profiles that only allow user namespaces while the kernel does not restrict them."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "packaging/klart-apparmor-userns"

USERNS_ONLY = """# This profile allows everything and only exists to give the
# application a name instead of having the label "unconfined"

abi <abi/4.0>,
include <tunables/global>

profile vscode /usr/share/code{/bin,}/code flags=(unconfined) {
  userns,

  # Site-specific additions and overrides. See local/README for details.
  include if exists <local/code>
}
"""
WITH_VARIABLE = """abi <abi/4.0>,
include <tunables/global>

@{chromium} = {,ungoogled-}chromium{,-browser}

profile chromium /usr/lib/@{chromium}/@{chromium} flags=(unconfined) {
  userns,
  include if exists <local/chromium>
}
"""
MORE_RULES = """abi <abi/4.0>,
include <tunables/global>
profile slirp4netns /usr/bin/slirp4netns flags=(unconfined) {
  userns,
  pivot_root,
  include if exists <local/slirp4netns>
}
"""
CONFINING = """abi <abi/4.0>,
include <tunables/global>
profile lsb_release {
  include <abstractions/base>
  /usr/bin/lsb_release r,
}
"""
COMPLAIN = """profile unprivileged_userns flags=(complain) {
  allow userns,
}
"""


class UsernsProfiles(unittest.TestCase):
    def run_script(self, folder, restrict):
        subprocess.run(["sh", str(SCRIPT), restrict], check=True, timeout=10,
                       env={**os.environ, "KLART_APPARMOR_DIR": str(folder)})
        return sorted(p.name for p in (folder / "disable").iterdir())

    def test_only_unconfined_userns_profiles_are_skipped_and_come_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, text in (("code", USERNS_ONLY), ("chromium", WITH_VARIABLE), ("slirp4netns", MORE_RULES),
                               ("lsb_release", CONFINING), ("unprivileged_userns", COMPLAIN)):
                (folder / name).write_text(text)
            (folder / "abstractions").mkdir()
            (folder / "abstractions/base").write_text("# not a profile\n")
            (folder / "disable").mkdir()
            os.symlink("/etc/apparmor.d/lsb_release", folder / "disable/lsb_release")  # aa-disable's own
            self.assertEqual(self.run_script(folder, "0"), ["chromium", "code", "lsb_release"])
            self.assertEqual(os.readlink(folder / "disable/code"), "../code")
            self.assertEqual(self.run_script(folder, "0"), ["chromium", "code", "lsb_release"])  # Again: no change.
            # The kernel restricts user namespaces: KLART's links go, the person's own stays.
            self.assertEqual(self.run_script(folder, "1"), ["lsb_release"])

    def test_no_profiles_and_no_folder_end_at_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "apparmor.d"
            empty.mkdir()
            subprocess.run(["sh", str(SCRIPT), "0"], check=True, timeout=10,  # Never waits for standard input.
                           env={**os.environ, "KLART_APPARMOR_DIR": str(empty)})
            self.assertEqual(list(empty.iterdir()), [])
            subprocess.run(["sh", str(SCRIPT), "0"], check=True, timeout=10,
                           env={**os.environ, "KLART_APPARMOR_DIR": str(Path(tmp) / "missing")})

    def test_runs_before_apparmor_and_in_the_image(self):
        unit = (ROOT / "packaging/klart-apparmor.conf").read_text()
        self.assertIn("ExecStartPre=-/usr/sbin/klart-apparmor-userns", unit)
        self.assertIn("After=systemd-sysctl.service", unit)
        hook = (ROOT / "live/config/hooks/normal/9100-klart-start.hook.chroot").read_text()
        self.assertIn("/usr/sbin/klart-apparmor-userns 0", hook)
        deb = (ROOT / "scripts/desktop-deb").read_text()
        self.assertIn('"usr/lib/systemd/system/apparmor.service.d/klart-apparmor.conf"', deb)
        self.assertIn('"usr/sbin/klart-apparmor-userns"', deb)


if __name__ == "__main__":
    unittest.main()
