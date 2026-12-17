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

    def test_password_only_in_offline_guest_as_hash(self):
        import secrets
        value = secrets.token_hex(12)
        answers = D["test_answers"](value)
        self.assertNotIn(value, answers)
        self.assertIn("user-password-crypted password $6$", answers)
        self.assertIn("user-password-crypted password !", D["ANSWERS"])
        self.assertIn("netcfg/enable boolean false", answers)
        self.assertNotIn("-qmp", D["vm_args"]("test.iso"))
        args = D["vm_args"]()
        self.assertEqual(args[args.index("-nic") + 1], "none")
        self.assertEqual(args[args.index("-qmp") + 1], "unix:monitor.sock,server=on,wait=off")

    def test_send_local_keys_and_return(self):
        from unittest.mock import patch
        with patch.dict(D["SMOKE"], qmp=lambda *a, **kw: calls.append(kw["keys"])), patch("time.sleep"):
            calls = []
            D["type_line"](None, "ab0")
        self.assertEqual(calls, [[{"type": "qcode", "data": k}] for k in ("a", "b", "0", "ret")])

    def test_only_new_disk_prompt_triggers_desktop_probe(self):
        import tempfile
        from unittest.mock import patch, Mock
        guest = D["run_guest"]
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            log = folder / "serial.log"
            log.write_bytes(b"old login:")
            def write_prompt(_):
                self.assertFalse(log.exists())
                log.write_bytes(b"test login:")
            login = Mock()
            with patch.dict(guest.__globals__, desktop_login=login), \
                    patch("time.sleep", side_effect=write_prompt), patch("subprocess.Popen") as proc:
                guest(folder, timeout=1, password="synthetic")
                login.assert_called_once_with(folder, "synthetic")
                self.assertNotIn("synthetic", str(proc.call_args))

    def test_uefi_uses_private_persistent_nvram(self):
        for iso in ("test.iso", None):
            args = D["vm_args"](iso, uefi=True)
            self.assertIn("q35,accel=kvm:tcg", args)
            self.assertEqual(args[args.index("-nic") + 1], "none")
            self.assertIn("if=pflash,unit=1,format=raw,file=vars.fd", args)
            self.assertTrue(any("readonly=on" in arg and "OVMF_CODE" in arg for arg in args))
            self.assertNotIn("OVMF_VARS", str(args))
            self.assertEqual("-cdrom" in args, bool(iso))
        self.assertNotIn("pflash", str(D["vm_args"]()))

    def test_uefi_checks_boot_partition_before_reporting_success(self):
        self.assertIn("/target/boot/efi/EFI/debian/grubx64.efi", D["test_answers"]("test", uefi=True))
        self.assertNotIn("grubx64.efi", D["test_answers"]("test"))
