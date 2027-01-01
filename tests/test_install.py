from pathlib import Path
import runpy
import sys
from unittest import TestCase
from unittest.mock import patch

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
                proc.return_value.wait.return_value = 0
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

    def test_write_scratch_before_acpi_shutdown(self):
        from unittest.mock import patch
        calls = []
        def message(channel, cmd, **kw):
            calls.append(kw.get("command-line") or
                         (kw["keys"][0]["data"] if "keys" in kw else cmd))
        with patch.dict(D["SMOKE"], qmp=message), patch("time.sleep"):
            D["save_note_and_shutdown"](None)
        self.assertEqual(calls, ["sendkey meta_l-s", *"klart", "ret", "esc", "system_powerdown"])

    def test_passwords_are_typed_on_a_swedish_keyboard(self):
        self.assertEqual(D["keys_for"]("a"), ["a"])
        self.assertEqual(D["keys_for"]("H"), ["shift", "h"])
        self.assertEqual([D["keys_for"](c) for c in "å-? "], [["bracket_left"], ["slash"], ["shift", "minus"], ["spc"]])

    def test_the_plan_for_an_encrypted_disk(self):
        import json
        plain, locked = (json.loads(D["klart_plan"]("prov-åäö?1", encrypt)) for encrypt in (False, True))
        self.assertTrue(plain["password_hash"].startswith("$6$") and "password" not in plain and not plain["encrypt"])
        self.assertTrue(locked["password"] == "prov-åäö?1" and locked["encrypt"])

    def test_the_question_is_back_when_its_second_line_is_the_longer_one(self):
        """What is typed before the question is back is lost, so the trial reads the screen for it."""
        def screen(*lines):
            w, h = 720, 400
            data = bytearray(bytes((0x20, 0x20, 0x28)) * (w * h))
            for top, start, width in lines:
                for y in range(top, top + 10):
                    data[(y * w + start) * 3:(y * w + start + width) * 3] = bytes((255, 255, 255)) * width
            return b"P6\n720 400\n255\n" + bytes(data)
        name, asked = (50, 36, 70), (82, 36, 179)
        first = D["second_line"](screen(name, asked))
        self.assertEqual(first, 179)
        opening = D["second_line"](screen(name, asked, (114, 36, 116), (130, 0, 340)))
        cursor = D["second_line"](screen(name, (82, 36, 197)))
        back = D["second_line"](screen(name, (82, 36, 233), asked[:0] + (114, 36, 179)))
        self.assertLess(max(opening, cursor), first * 1.14)
        self.assertGreater(back, first * 1.14)
        self.assertEqual(D["second_line"](screen()), 0)

    def test_the_question_is_known_by_klarts_dark_screen(self):
        def screen(colour):
            return b"P6\n40 30\n255\n" + bytes(colour) * 1200
        sys.path.insert(0, str(ROOT / "desktop"))
        import palette
        self.assertEqual("#" + D["PAPER"].hex(), palette.DARK["paper"])
        self.assertTrue(D["paper"](screen(D["PAPER"])))
        self.assertTrue(D["paper"](screen((0x20, 0x20, 0x28))))  # As the VGA text screen shows it.
        self.assertFalse(D["paper"](screen((0, 0, 0))))
        # UEFI on QEMU's standard card: the kernel's four bytes a pixel, shown as three.
        striped = b"P6\n40 30\n255\n" + bytes.fromhex("181c1e1c1e001e001800181c") * 300
        self.assertTrue(D["paper"](striped))

    # What the console shows of the question about memory: the command itself, and then the answer.
    MEMORY = (b'test -e /usr/lib/tmpfiles.d/klart-minne.conf && echo KLART_MINNE_""$(cat ...) '
              b'|| echo KLART_MINNE_""SAKNAS\r\nKLART_MINNE_%s\r\n')

    def test_an_installed_system_must_have_its_compressed_memory_on(self):
        from unittest.mock import Mock
        read_note = D["read_note"]

        def answered(answer):
            with patch.dict(read_note.__globals__, expect_console=Mock()), \
                    patch("select.select", return_value=([1], [], [])), patch("builtins.print") as shown, \
                    patch("os.read", side_effect=[b"Password: ", self.MEMORY % answer]):
                read_note(Mock(), "testonly")
            return shown.call_args.args[0]
        self.assertEqual(answered(b"Y"), "PASS compressed memory is on")
        self.assertEqual(answered(b"SAKNAS"), "SKIP an ISO without compressed memory")
        self.assertRaises(RuntimeError, answered, b"N")

    def test_second_boot_uses_same_disk_and_verifies_exact_note(self):
        from unittest.mock import patch
        import hashlib
        digest = hashlib.sha256(b"klart\n").hexdigest().encode()
        with patch("subprocess.Popen") as launch, patch("select.select", return_value=([1], [], [])), \
                patch("os.read", side_effect=[b"log", b"in:", b"Password: ", b"user$ ",
                                               digest[:40], digest[40:]+b"  /home/testuser/",
                                               b"dpkg-query ... || echo KLART_LIVE_\"\"GONE\r\nKLART_LIVE_GONE\r\n",
                                               self.MEMORY % b"Y",
                                               b'cat x; echo KLART_METRICS_""END\r\ncat x; echo KLART_METRICS_""END\r\nMETRIC sok_p95_ms 6.1\r\n'
                                               b'METRIC bad;name 1\r\nKLART_METRICS_END\r\n',
                                               b'BLAME 9.1s NetworkManager-wait-online.service\r\n'
                                               b'CHAIN graphical.target @30.8s\r\nKLART_BOOT_END\r\n']), \
                patch("builtins.print") as shown:
            D["verify_second_boot"](Path("/tmp"), "testonly", True)
        printed = [c.args[0] for c in shown.call_args_list if c.args]
        self.assertIn("METRIC vm_sok_p95_ms 6.1", printed)
        self.assertIn("BOOT BLAME 9.1s NetworkManager-wait-online.service", printed)
        self.assertIn("PASS no live-boot, live-config or live-tools on the installed disk", printed)
        self.assertFalse(any("bad" in str(p) for p in printed))
        args = launch.call_args.args[0]
        self.assertIn("file=disk.qcow2,if=virtio,format=qcow2", args)
        self.assertIn("if=pflash,unit=1,format=raw,file=vars.fd", args)
        self.assertNotIn("-cdrom", args)
        self.assertNotIn("-qmp", args)
        self.assertNotIn("testonly", str(args))
        self.assertEqual(args[args.index("-nic")+1], "none")
        writes = launch.return_value.__enter__.return_value.stdin.write.call_args_list
        self.assertEqual([x.args[0] for x in writes], [
            b"testuser\n", b"testonly\n", b'sha256sum "$HOME/.local/share/klart/scratch.txt"\n',
            b"dpkg-query -W -f='${db:Status-Abbrev} ${Package}\\n' 'live-*' 2>/dev/null | grep -q '^ii' "
            b'|| echo KLART_LIVE_""GONE\n',
            b'test -e /usr/lib/tmpfiles.d/klart-minne.conf && '
            b'echo KLART_MINNE_""$(cat /sys/module/zswap/parameters/enabled) || echo KLART_MINNE_""SAKNAS\n',
            b'cat "$HOME/.cache/klart/matning.txt"; echo KLART_METRICS_""END\n',
            b'systemd-analyze blame --no-pager | head -20 | sed "s/^/BLAME /"; '
            b'systemd-analyze critical-chain graphical.target --no-pager | sed "s/^/CHAIN /"; '
            b'echo KLART_BOOT_""END\n'])

    def test_missing_note_and_timeout_must_fail_without_logging_console(self):
        from unittest.mock import patch, Mock
        with patch("select.select", return_value=([1], [], [])), \
                patch("os.read", side_effect=[b"login:", b"Password:", b"$ ", b"private output", b""]):
            with self.assertRaisesRegex(RuntimeError, "^Second boot console closed early$"):
                D["read_note"](Mock(), "testonly")
        with patch("select.select", return_value=([], [], [])):
            with self.assertRaises(TimeoutError):
                D["read_note"](Mock(), "testonly")

    def test_guest_recovery_protocol(self):
        from unittest.mock import patch, Mock
        guest = D["recover_guest"]
        proc = Mock(returncode=0)
        expect = Mock()
        with patch.dict(guest.__globals__, expect_console=expect):
            guest(proc, "temporary")
        commands = [c.args[0] for c in proc.stdin.write.call_args_list]
        self.assertIn(b"mount -o ro /dev/sr0 /mnt", commands[0])
        self.assertNotIn(b"temporary", commands[0])
        self.assertEqual(commands[1:], [b"temporary\n"])
        self.assertEqual([c.args[1] for c in expect.call_args_list],
                         [b"KLART_testuser_PROMPT", b"VM_STAGE hardware",
                          b"VM_STAGE upgrade", b"VM_STAGE rollback"])
        proc.reset_mock()
        expect.side_effect = TimeoutError
        with patch.dict(guest.__globals__, expect_console=expect), self.assertRaises(TimeoutError):
            guest(proc, "temporary")
        self.assertEqual(proc.stdin.write.call_count, 1)


class Settled(TestCase):
    """The installed desktop is probed once it holds still, not after a fixed 32 seconds."""

    def frames(self, *pixels):
        made = iter(pixels)

        def shoot(_channel, _command, filename):
            value = next(made)
            Path(filename).write_bytes(b"P6\n4 4\n255\n" + bytes([value]) * 48)
        return shoot

    def test_waits_for_the_desktop_to_hold_still(self):
        import tempfile
        console = D["SMOKE"]["fingerprint"](b"P6\n4 4\n255\n" + bytes(48))
        with tempfile.TemporaryDirectory() as tmp, patch("time.sleep") as nap:
            # The console, the desktop drawing, then twice the same desktop.
            with patch.dict(D["SMOKE"], qmp=self.frames(0, 0, 90, 200, 200)):
                self.assertTrue(D["settled"](None, Path(tmp), console, 60))
            self.assertEqual(nap.call_count, 4)
            with patch.dict(D["SMOKE"], qmp=self.frames(*[0] * 50)), patch("time.monotonic", side_effect=range(0, 100, 5)):
                self.assertFalse(D["settled"](None, Path(tmp), console, 20), "still the console")

    def test_longer_without_kvm(self):
        self.assertTrue(D["emulated"]("/nonexistent/kvm"))
        source = (ROOT / "scripts/install-smoke").read_text()
        self.assertIn("240 if slow else 120", source)
        self.assertIn("150 if slow else 90", source)
        self.assertNotIn("time.sleep(32)", source)
        self.assertIn("32 - (time.monotonic() - typed)", source)  # Never sooner than before.
