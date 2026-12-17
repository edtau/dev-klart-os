from pathlib import Path
import runpy
import subprocess
import tempfile
from unittest import TestCase
from unittest.mock import Mock

VM = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/vm"))


class VirtualMachine(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.iso = self.root / VM["ISO"]
        self.iso.parent.mkdir()
        self.iso.touch()
        self.disk = self.root / "build/test.qcow2"

    def test_live_has_no_disk(self):
        plan = VM["commands"]("live", self.root)
        self.assertEqual(plan[0][0], "sha256sum")
        self.assertIn("-cdrom", plan[-1])
        self.assertNotIn("-drive", plan[-1])
        self.assertIn("none", plan[-1])

    def test_install_and_reboot(self):
        plan = VM["commands"]("install", self.root)
        self.assertEqual(plan[1][0:2], ["qemu-img", "create"])
        self.assertIn("-drive", plan[-1])
        self.assertIn("-cdrom", plan[-1])
        self.disk.parent.mkdir()
        self.disk.touch()
        self.iso.unlink()
        reboot = VM["commands"]("disk", self.root)
        self.assertIn("-drive", reboot[-1])
        self.assertNotIn("-cdrom", reboot[-1])

    def test_refuse_overwrite(self):
        self.disk.parent.mkdir()
        self.disk.touch()
        with self.assertRaises(FileExistsError):
            VM["commands"]("install", self.root)

    def test_refuse_symlink(self):
        self.disk.parent.mkdir()
        self.disk.symlink_to(self.iso)
        with self.assertRaises(ValueError):
            VM["commands"]("disk", self.root)

    def test_missing_files(self):
        self.iso.unlink()
        for mode in ("install", "live", "disk"):
            with self.assertRaises(FileNotFoundError):
                VM["commands"](mode, self.root)

    def test_abort_after_digest_error(self):
        fake = Mock(side_effect=subprocess.CalledProcessError(1, ["sha256sum"]))
        with self.assertRaises(subprocess.CalledProcessError):
            VM["run"]("live", self.root, fake)
        fake.assert_called_once_with(["sha256sum", "--check", "SHA256SUMS"],
                                     cwd=self.iso.parent, check=True)
