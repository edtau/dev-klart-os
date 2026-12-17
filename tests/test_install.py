from pathlib import Path
import runpy
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
D = runpy.run_path(str(ROOT / "scripts/install-smoke"))


class InstallerTest(TestCase):
    def test_isolated_disk(self):
        args = D["vm_args"]("test.iso")
        self.assertIn("file=disk.qcow2,if=virtio,format=qcow2", args)
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertNotIn("/dev/", " ".join(args))
        self.assertIn("vm.gz", args)

    def test_disk_boot_has_no_installer(self):
        args = D["vm_args"]()
        for arg in ("-cdrom", "-kernel", "-initrd", "-append"):
            self.assertNotIn(arg, args)

    def test_answers_are_test_only(self):
        self.assertIn("/dev/vda", D["ANSWERS"])
        self.assertNotIn("partman-auto", (ROOT / "scripts/build").read_text())
        self.assertFalse(list((ROOT / "live").rglob("*preseed*")))
