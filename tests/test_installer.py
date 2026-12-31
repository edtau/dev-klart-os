"""Installera KLART OS: disk choice, answers, and the exact steps, without touching a disk."""
import tempfile
import json
from pathlib import Path
import runpy
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import installer  # noqa: E402

LSBLK = json.dumps({"blockdevices": [
    {"name": "sda", "path": "/dev/sda", "type": "disk", "size": 256060514304, "model": "Samsung  SSD 860",
     "rm": False, "ro": False, "children": [
         {"name": "sda1", "path": "/dev/sda1", "type": "part", "size": 104857600, "fstype": "vfat", "label": None},
         {"name": "sda3", "path": "/dev/sda3", "type": "part", "size": 120000000000, "fstype": "ntfs", "label": "Windows"}]},
    {"name": "sdb", "path": "/dev/sdb", "type": "disk", "size": 32000000000, "model": "SanDisk", "rm": True,
     "ro": False, "children": [{"name": "sdb1", "path": "/dev/sdb1", "type": "part", "size": 2000000000,
                                "fstype": "iso9660", "label": "KLART_OS_13"}]},
    {"name": "nvme0n1", "path": "/dev/nvme0n1", "type": "disk", "size": 8000000000, "model": "Tiny", "rm": False, "ro": False},
    {"name": "loop0", "path": "/dev/loop0", "type": "loop", "size": 2000000000},
    {"name": "sr0", "path": "/dev/sr0", "type": "rom", "size": 2000000000},
]})


def answers(**changes):
    data = {"disk": "/dev/sda", "confirm": "/dev/sda", "full_name": "Eddie Test", "user": "eddie",
            "hostname": "klart-eddie", "timezone": "Europe/Stockholm", "keyboard": "se",
            "locale": "sv_SE.UTF-8", "password": "hemligt1"}
    data.update(changes)
    return data


class Disks(unittest.TestCase):
    def test_lists_whole_disks_with_reasons(self):
        found = installer.disks(LSBLK, "/dev/sdb1")
        self.assertEqual([d.path for d in found], ["/dev/sda", "/dev/nvme0n1", "/dev/sdb"])
        sda, nvme, usb = found
        self.assertEqual(sda.reason, "")
        self.assertEqual(sda.contents, ["FAT 0,1 GB", "Windows 120 GB"])
        self.assertEqual(sda.label, "Disk 256 GB · Samsung SSD 860  (/dev/sda)")
        self.assertEqual(nvme.reason, "Mindre än 16 GB")
        self.assertEqual(usb.reason, "KLART OS startar från den här")
        self.assertTrue(usb.label.startswith("USB-disk 32 GB"))  # Swedish here; T() gives "USB disk" in English.

    def test_partition_names(self):
        self.assertEqual(installer.partition("/dev/sda", 3), "/dev/sda3")
        self.assertEqual(installer.partition("/dev/nvme0n1", 2), "/dev/nvme0n1p2")
        self.assertEqual(installer.partition("/dev/mmcblk0", 1), "/dev/mmcblk0p1")
        self.assertEqual(installer.partition("/dev/vda", 1), "/dev/vda1")

    def test_secure_boot_reads_the_efi_variable(self):
        self.assertTrue(installer.secure_boot(lambda p: b"\x06\x00\x00\x00\x01"))
        self.assertFalse(installer.secure_boot(lambda p: b"\x06\x00\x00\x00\x00"))
        self.assertFalse(installer.secure_boot(lambda p: (_ for _ in ()).throw(OSError())))


class Answers(unittest.TestCase):
    def test_suggestions(self):
        self.assertEqual(installer.username_from("Åsa Öberg"), "asa")
        self.assertEqual(installer.username_from("  Eddie T"), "eddie")
        self.assertEqual(installer.username_from("2Pac"), "pac")
        self.assertEqual(installer.hostname_from("asa"), "klart-asa")

    def test_checks_speak_swedish(self):
        self.assertEqual(installer.check_username("eddie"), "")
        self.assertIn("små bokstäver", installer.check_username("Eddie"))
        self.assertIn("används redan", installer.check_username("root"))
        self.assertIn("används redan", installer.check_username("systemd-x"))
        self.assertEqual(installer.check_hostname("klart-1"), "")
        self.assertTrue(installer.check_hostname("-klart"))
        self.assertIn("minst 6", installer.check_password("abc", "abc"))
        self.assertIn("inte lika", installer.check_password("abcdef", "abcdeg"))

    def test_a_password_that_can_be_typed_when_the_computer_starts(self):
        # The text screen comes before the desktop: å on an American keyboard would shut the person out.
        for keyboard, password in (("se", "blåbär-Ö1 ~^"), ("no", "blåbær"), ("us", "blueberry"), ("de", "süßigkeit")):
            self.assertEqual(installer.check_letters(password, keyboard), "", password)
        for keyboard, password in (("us", "blåbär"), ("se", "pris 5 €"), ("de", "blåbär"), ("se", "hem\tligt")):
            self.assertIn("går inte att skriva", installer.check_letters(password, keyboard))
            with self.assertRaises(ValueError):
                installer.plan_from(answers(keyboard=keyboard, password=password))

    def test_an_encrypted_disk_needs_the_password_itself_and_a_longer_one(self):
        self.assertTrue(installer.plan_from(answers(encrypt=True)).encrypt)
        self.assertFalse(installer.plan_from(answers()).encrypt)
        self.assertFalse(installer.plan_from(answers(encrypt="ja")).encrypt)
        self.assertEqual(installer.plan_from(answers(password="sexton")).password, "sexton")
        for wrong in ({"password": "sjutton"}, {"password": "", "password_hash": "$6$s$h"}):
            with self.assertRaises(ValueError):
                installer.plan_from(answers(encrypt=True, **wrong))

    def test_whether_the_processor_encrypts_by_itself(self):
        self.assertTrue(installer.quick_encryption(lambda: "model name : x\nflags\t\t: fpu aes avx\n"))
        self.assertFalse(installer.quick_encryption(lambda: "model name : aes\nflags\t\t: fpu sse2\n"))

    def test_plan_needs_the_disk_confirmed(self):
        self.assertEqual(installer.plan_from(answers()).user, "eddie")
        for bad in (answers(confirm="/dev/sdb"), answers(confirm=None), answers(disk="/dev/sda; rm"),
                    answers(user="root"), answers(password="kort"), answers(full_name="a:b"),
                    answers(keyboard="xx"), answers(timezone="../etc/passwd"), {"disk": "/dev/sda"}):
            with self.assertRaises(ValueError):
                installer.plan_from(bad)
        with self.assertRaises(ValueError):
            installer.plan_from(answers(timezone="Europe/Atlantis"), {"Europe/Stockholm"})
        plan = installer.plan_from(answers(password="", password_hash="$6$salt$hash"))
        self.assertEqual(plan.password_hash, "$6$salt$hash")

    def test_sweden_is_offered_although_zone1970_folds_it_into_berlin(self):
        files = {"/usr/share/zoneinfo/zone.tab": "SE\t+5920+01803\tEurope/Stockholm\n",
                 "/usr/share/zoneinfo/zone1970.tab": "DE,DK,NO,SE,SJ\t+5230+01322\tEurope/Berlin\n"}
        self.assertEqual(installer.read_zones(files.__getitem__), ["Europe/Berlin", "Europe/Stockholm"])
        self.assertEqual(installer.read_zones(lambda p: (_ for _ in ()).throw(OSError())), ["Europe/Stockholm"])

    def test_time_zones_from_the_table(self):
        tab = "# comment\nSE\t+5920+01803\tEurope/Stockholm\nUS\t+404251-0740023\tAmerica/New_York\tEastern\n"
        self.assertEqual(installer.zones(tab), ["America/New_York", "Europe/Stockholm"])


class Steps(unittest.TestCase):
    def plan(self, **changes):
        return installer.plan_from(answers(**changes))

    def flat(self, steps):
        return [a for _, _, actions in steps for a in actions]

    def test_layout_boots_on_bios_and_uefi(self):
        script = installer.sfdisk_script()
        self.assertTrue(script.startswith("label: gpt\n"))
        self.assertIn("size=1MiB, type=21686148-6449-6E6F-744E-656564454649", script)
        self.assertIn("size=512MiB, type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B", script)
        flat = self.flat(installer.steps(self.plan(), uefi=False))
        commands = [a for a in flat if isinstance(a, list)]
        self.assertIn(["mkfs.vfat", "-F", "32", "-n", "EFI", "/dev/sda2"], commands)
        self.assertIn(["mkfs.ext4", "-F", "-q", "-L", "KLART", "/dev/sda3"], commands)
        grub = [c for c in commands if "grub-install" in c]
        self.assertEqual(len(grub), 2)  # BIOS, and the removable EFI path for moving the disk.
        self.assertIn("--target=i386-pc", grub[0])
        self.assertIn("--removable", grub[1])
        uefi = [c for c in self.flat(installer.steps(self.plan(), uefi=True)) if isinstance(c, list) and "grub-install" in c]
        self.assertIn("--bootloader-id=klart", uefi[-1])

    def test_an_encrypted_disk(self):
        steps = installer.steps(self.plan(encrypt=True, disk="/dev/nvme0n1", confirm="/dev/nvme0n1"), True)
        flat = self.flat(steps)
        self.assertEqual(sum(share for _, share, _ in steps), 100)
        table = installer.sfdisk_script(True)
        self.assertEqual([line.split("name=")[1] for line in table.splitlines()[1:]], ['"BIOS"', '"EFI"', '"START"', '"KLART"'])
        self.assertIn(installer.TYPES["luks"], table.splitlines()[-1])
        # /boot is readable for GRUB, everything else lies in the opened disk, the swap file too.
        self.assertIn(("crypt", "/dev/nvme0n1p4"), flat)
        order = [flat.index(action) for action in (
            ("crypt", "/dev/nvme0n1p4"), ["mkfs.ext4", "-F", "-q", "-L", "KLART", "/dev/mapper/klart"],
            ["mount", "/dev/mapper/klart", installer.TARGET], ["mount", "/dev/nvme0n1p3", installer.TARGET + "/boot"],
            ["mkdir", "-p", installer.TARGET + "/boot/efi"], ("crypttab",),
            ["chroot", installer.TARGET, "setupcon", "--save-only"], ["chroot", installer.TARGET, "sh", "-c", installer.INITRAMFS],
            ["chroot", installer.TARGET, "sh", "-c", installer.OPENS])]
        self.assertEqual(order, sorted(order))
        self.assertIn("UUID=b  /boot ", installer.fstab("r", "e", "b"))
        self.assertNotIn("/boot ", installer.fstab("r", "e"))
        line = installer.crypttab("abc").splitlines()[-1].split()
        self.assertEqual(line[:3], ["klart", "UUID=abc", "none"])
        self.assertIn("tries=0", line[3].split(","))
        self.assertIn("keyscript=" + installer.ASK, line[3].split(","))
        plain = self.flat(installer.steps(self.plan(), True))
        self.assertFalse([a for a in plain if a[0] in ("crypt", "crypttab") or installer.OPENS in a])

    def test_the_disks_password_goes_on_stdin_and_the_memory_fits_the_computer(self):
        for kilobytes, wanted in ((16_000_000, 1048576), (2_000_000, 500_000), (100_000, 65536)):
            commands = installer.crypt_commands("/dev/vda4", "hemligt123", kilobytes)
            self.assertEqual([stdin for _c, stdin in commands], ["hemligt123"] * 2)
            self.assertNotIn("hemligt123", json.dumps([c for c, _ in commands]))
            self.assertEqual(commands[0][0][commands[0][0].index("--pbkdf-memory") + 1], str(wanted))
            self.assertEqual(commands[0][0][-1], "/dev/vda4")

    def test_the_question_at_start(self):
        import os
        import subprocess
        for code, question, wrong in (("sv", "Lösenord för disken:", "Fel lösenord"), ("en", "Password for the disk:", "Wrong password")):
            with tempfile.TemporaryDirectory() as tmp:
                ask, screen = Path(tmp, "askpass"), Path(tmp, "console")
                ask.write_text(f'#!/bin/sh\nprintf "%s" "$1" >> {screen}\nprintf "%s" "$ANSWER"\n')
                ask.chmod(0o755)
                script = installer.ask_script(code).replace("/lib/cryptsetup/askpass", str(ask)).replace("> /dev/console", f">> {screen}")
                for tried in ("0", "2"):
                    screen.write_text("")
                    env = {"PATH": "/usr/bin:/bin", "CRYPTTAB_TRIED": tried, "ANSWER": "å%s \\n b"}
                    out = subprocess.run(["sh", "-c", script], env=env, capture_output=True, check=True)
                    self.assertEqual(out.stdout.decode(), "å%s \\n b")  # Exactly what was typed, nothing after it.
                    self.assertEqual(out.stderr, b"")
                    shown = screen.read_text()
                    self.assertIn(question, shown)
                    self.assertIn("KLART OS", shown)
                    self.assertEqual(wrong in shown, tried == "2")
                    self.assertNotIn("\\", shown)  # Every colour code reached the screen as one.
        self.assertTrue(os.path.isabs(installer.ASK))

    def test_a_start_file_that_cannot_open_the_disk_stops_the_installation(self):
        import subprocess
        parts = ["usr/sbin/cryptsetup", "cryptroot/crypttab", "etc/klart/disklas", "usr/lib/cryptsetup/askpass",
                 "etc/console-setup/cached_UTF-8_del.kmap"]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "boot").mkdir()
            (Path(tmp) / "boot/initrd.img-6.12").write_text("")
            tool = Path(tmp) / "lsinitramfs"
            script = installer.OPENS.replace("/boot/", f"{tmp}/boot/")
            for missing in [None, *parts]:
                tool.write_text("#!/bin/sh\n" + "".join(f"echo {part}\n" for part in parts if part != missing))
                tool.chmod(0o755)
                done = subprocess.run(["sh", "-c", script], env={"PATH": f"{tmp}:/usr/bin:/bin"}, capture_output=True, text=True)
                self.assertEqual(done.returncode == 0, missing is None, missing)

    def test_order_copy_then_configure_then_boot(self):
        titles = [title for title, _, _ in installer.steps(self.plan(), True)]
        self.assertEqual(titles[0], "Förbereder disken")
        self.assertLess(titles.index("Kopierar KLART OS"), titles.index("Skapar ditt konto"))
        self.assertLess(titles.index("Tar bort livesystemets delar"), titles.index("Gör startfilen"))
        self.assertEqual(titles[-2:], ["Installerar startmenyn", "Avslutar"])
        self.assertEqual(sum(share for _, share, _ in installer.steps(self.plan(), True)), 100)

    def test_files_for_the_new_system(self):
        flat = self.flat(installer.steps(self.plan(keyboard="no", locale="en_US.UTF-8", timezone="Europe/Oslo"), True))
        files = {a[1]: a[2] for a in flat if isinstance(a, tuple) and a[0] == "write"}
        self.assertEqual(files["/etc/hostname"], "klart-eddie\n")
        self.assertIn('XKBLAYOUT="no"', files["/etc/default/keyboard"])
        self.assertEqual(files["/etc/default/locale"], "LANG=en_US.UTF-8\nLANGUAGE=en\n")
        self.assertIn("en_US.UTF-8 UTF-8", files["/etc/locale.gen"])
        self.assertEqual(files["/etc/machine-id"], "")
        self.assertIn("GRUB_TIMEOUT=1\nGRUB_TIMEOUT_STYLE=hidden\n", files["/etc/default/grub"])
        # grub.d is read after /etc/default/grub: the image's visible-menu file must not win.
        self.assertTrue(files["/etc/default/grub.d/klart.cfg"].endswith("GRUB_TIMEOUT=1\nGRUB_TIMEOUT_STYLE=hidden\n"))
        self.assertIn("contrib", files["/etc/apt/sources.list.d/debian.sources"])
        self.assertIn(["ln", "-sf", "/usr/share/zoneinfo/Europe/Oslo", installer.TARGET + "/etc/localtime"], flat)
        self.assertIn(("fstab",), flat)
        fstab = installer.fstab("root-uuid", "efi-uuid")
        self.assertIn("UUID=root-uuid  /          ext4", fstab)
        self.assertIn("/swapfile  none  swap", fstab)

    def test_every_kernel_gets_its_own_start_file(self):
        import subprocess
        flat = self.flat(installer.steps(self.plan(), True))
        self.assertIn(["chroot", installer.TARGET, "sh", "-c", installer.INITRAMFS], flat)
        self.assertNotIn(["chroot", installer.TARGET, "update-initramfs", "-u", "-k", "all"], flat)
        with tempfile.TemporaryDirectory() as tmp:
            bin_ = Path(tmp)
            (bin_ / "update-initramfs").write_text(f"#!/bin/sh\necho \"$@\" >> {tmp}/calls\n")
            (bin_ / "update-initramfs").chmod(0o755)
            # Every path is moved: on a computer with KLART the real tool exists and would be run.
            orig = bin_ / "update-initramfs.orig.initramfs-tools"
            script = installer.INITRAMFS.replace("/boot/", f"{tmp}/boot/").replace("/lib/modules/", f"{tmp}/modules/")
            script = script.replace("/usr/sbin/update-initramfs.orig.initramfs-tools", str(orig))
            self.assertNotIn("/usr/sbin/", script)
            (bin_ / "boot").mkdir()
            for v in ("6.12.1-amd64", "6.12.2-amd64", "6.12.3-gone"):
                (bin_ / f"boot/vmlinuz-{v}").write_text("kernel")
            for v in ("6.12.1-amd64", "6.12.2-amd64"):  # A kernel without its modules is skipped.
                (bin_ / f"modules/{v}").mkdir(parents=True)
            (bin_ / "boot/initrd.img-6.12.1-amd64").write_text("old")
            subprocess.run(["sh", "-c", script], check=True, env={"PATH": f"{tmp}:/usr/bin:/bin"})
            self.assertEqual((bin_ / "calls").read_text().split("\n")[:2], ["-c -t -k 6.12.1-amd64", "-c -t -k 6.12.2-amd64"])
            # live-tools' stand-in, which does nothing on a live system, is passed by.
            orig.write_text(f"#!/bin/sh\necho real \"$@\" >> {tmp}/calls\n")
            orig.chmod(0o755)
            (bin_ / "calls").unlink()
            subprocess.run(["sh", "-c", script], check=True, env={"PATH": f"{tmp}:/usr/bin:/bin"})
            self.assertEqual((bin_ / "calls").read_text().split("\n")[:2], ["real -c -t -k 6.12.1-amd64", "real -c -t -k 6.12.2-amd64"])
            # No start file at all afterwards is a failed installation, not a silent one.
            (bin_ / "boot/initrd.img-6.12.1-amd64").unlink()
            failed = subprocess.run(["sh", "-c", script], env={"PATH": f"{tmp}:/usr/bin:/bin"}, capture_output=True)
            self.assertNotEqual(failed.returncode, 0)

    def test_live_packages_are_removed_only_if_present(self):
        remove = installer.removable_packages("live-boot\nlive-config\nlive-tools\n$(evil)\n", {"live-boot", "live-config"})
        self.assertEqual(remove, ["live-boot", "live-config"])
        flat = self.flat(installer.steps(self.plan(), True, remove=remove))
        self.assertIn(["chroot", installer.TARGET, "dpkg", "--purge", "live-boot", "live-config"], flat)

    def test_the_live_system_goes_even_without_live_builds_list(self):
        # The ISO has no live/filesystem.packages-remove: the installed system kept live-boot.
        installed = {"live-boot", "live-boot-doc", "live-boot-initramfs-tools", "live-config", "live-config-doc",
                     "live-config-systemd", "live-tools", "klart-desktop", "bash"}
        self.assertEqual(installer.removable_packages("", installed), list(installer.LIVE_PACKAGES))
        self.assertNotIn("klart-desktop", installer.removable_packages("", installed))
        # What opens an encrypted disk stays only where there is one, whatever live-build lists.
        both = installed | {"cryptsetup-initramfs"}
        self.assertIn("cryptsetup-initramfs", installer.removable_packages("", both, encrypt=False))
        self.assertNotIn("cryptsetup-initramfs", installer.removable_packages("cryptsetup-initramfs", both, encrypt=True))
        # The start file is made after they are gone, so live-boot is not in it.
        titles = [title for title, _share, _actions in installer.steps(self.plan(), True, remove=["live-boot"])]
        self.assertLess(titles.index("Tar bort livesystemets delar"), titles.index("Gör startfilen"))

    def test_the_image_marks_the_live_parts_for_removal(self):
        root = Path(__file__).resolve().parents[1]
        live = (root / "live/config/package-lists/live.list.chroot_live").read_text().split()
        self.assertEqual(live, ["live-boot", "live-config", "live-config-systemd"])
        chroot = (root / "live/config/package-lists/klart.list.chroot").read_text().split()
        self.assertFalse(set(live) & set(chroot))
        self.assertIn("rm -f config/package-lists/live.list.chroot", (root / "scripts/build").read_text())

    def test_boot_parts_stay_after_install(self):
        listed = "live-boot\nsquashfs-tools\ngrub-pc-bin\ngrub-efi-amd64-bin\ngrub2-common\nefibootmgr\n"
        installed = set(listed.split())
        self.assertEqual(installer.removable_packages(listed, installed), ["live-boot", "squashfs-tools"])

        self.assertFalse(any(isinstance(a, list) and "purge" in a for a in self.flat(installer.steps(self.plan(), True))))

    def test_password_goes_on_stdin_never_in_a_command(self):
        commands = installer.account_commands(self.plan(), {"sudo", "audio", "users", "netdev"})
        useradd, _ = commands[0]
        self.assertEqual(useradd[-3:], ["-G", "sudo,audio,netdev,users", "eddie"])
        self.assertIn("Eddie Test", useradd)
        self.assertEqual(commands[1], (["chroot", installer.TARGET, "chpasswd"], "eddie:hemligt1\n"))
        self.assertNotIn("hemligt1", json.dumps([c for c, _ in commands]))
        hashed = installer.account_commands(self.plan(password="", password_hash="$6$s$h"), set())
        self.assertEqual(hashed[1][0][-3:], ["-p", "$6$s$h", "eddie"])

    def test_serial_console_is_kept(self):
        self.assertEqual(installer.console_options("BOOT_IMAGE=/live/vmlinuz boot=live console=ttyS0,115200n8 quiet"),
                         "console=ttyS0,115200n8")
        self.assertEqual(installer.console_options("console=tty0 console=ttyS1 console=$(x)"), "console=tty0 console=ttyS1")
        files = {a[1]: a[2] for a in self.flat(installer.steps(self.plan(), True, boot_options="console=ttyS0"))
                 if isinstance(a, tuple) and a[0] == "write"}
        self.assertIn('GRUB_CMDLINE_LINUX="console=ttyS0"', files["/etc/default/grub"])

    def test_copy_progress(self):
        self.assertEqual(installer.percent("42\n"), 42)
        self.assertIsNone(installer.percent("Parallel unsquashfs: Using 2 processors"))
        self.assertIsNone(installer.percent("140"))


class Runner(unittest.TestCase):
    def test_runner_refuses_without_yes_and_hides_the_hash_in_its_log(self):
        R = runpy.run_path(str(ROOT / "packaging/klart-install"))
        self.assertEqual(R["main"]([]), 2)
        self.assertEqual(R["shown"](["chroot", "/t", "usermod", "-p", "$6$x$y", "eddie"]),
                         "chroot /t usermod -p ••• eddie")


if __name__ == "__main__":
    unittest.main()


class Launcher(unittest.TestCase):
    def test_klart_install_opens_the_window(self):
        from unittest.mock import Mock, patch
        K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        call = Mock(return_value=0)
        with patch.dict(K["main"].__globals__, hand_over=call, shelf=lambda name, **kw: None):
            K["main"]("install")
        call.assert_called_once_with(["/usr/bin/python3", "-B", "/usr/share/klart/installerapp.py"])

    def test_boot_parts_come_from_the_pool_newest_first(self):
        import subprocess, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            pool = Path(tmp, "pool/main/g")
            pool.mkdir(parents=True)
            for name in ("grub2-common_2.12-9_amd64.deb", "grub2-common_2.12-9+deb13u4_amd64.deb",
                         "grub-pc-bin_2.12-9+deb13u4_amd64.deb", "grub-efi-amd64-bin_2.12-9+deb13u4_amd64.deb",
                         "grub-efi-amd64-unsigned_2.12-9+deb13u4_amd64.deb",
                         "grub-efi-amd64-signed_1+2.12_amd64.deb"):
                Path(pool, name).write_text("")
            bin_dir = Path(tmp, "bin")
            bin_dir.mkdir()
            Path(bin_dir, "dpkg").write_text('#!/bin/sh\necho "$@"\n')
            Path(bin_dir, "dpkg").chmod(0o755)
            script = installer.BOOT_PARTS.replace(installer.MEDIUM_IN_TARGET, tmp)
            env = {"PATH": f"{bin_dir}:/usr/bin:/bin"}
            out = subprocess.run(["sh", "-c", script], capture_output=True, text=True, env=env, check=True).stdout
            self.assertIn("grub2-common_2.12-9+deb13u4_amd64.deb", out)
            self.assertNotIn("grub2-common_2.12-9_amd64.deb", out)
            self.assertNotIn("amd64-signed", out)
            self.assertIn("--skip-same-version", out)
            self.assertIn(f" {tmp}/pool/main/g/grub-pc-bin_", out)  # Absolute: apt installs the file itself.
            Path(pool, "grub-pc-bin_2.12-9+deb13u4_amd64.deb").unlink()
            failed = subprocess.run(["sh", "-c", script], capture_output=True, text=True, env=env)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("grub-pc-bin saknas", failed.stderr)

    def test_live_system_has_no_grub_parts_for_debians_installer(self):
        listed = (ROOT / "live/config/package-lists/klart.list.chroot").read_text().split()
        for name in installer.KEEP:
            self.assertNotIn(name, listed, "Debian's installer fails on BIOS with GRUB parts in the live system")

    def test_grub_is_renewed_after_kernel_updates(self):
        hook = ROOT / "live/config/includes.chroot/etc/kernel/postinst.d/zz-klart-grub"
        self.assertTrue(hook.stat().st_mode & 0o111)
        self.assertIn("exec update-grub", hook.read_text())
        self.assertEqual(hook.read_text(), (hook.parent.parent / "postrm.d/zz-klart-grub").read_text())


class Messages(unittest.TestCase):
    def test_the_installers_own_messages_are_in_english_too(self):
        """klart-install sends its errors as FEL lines; the window shows them in the desktop's language."""
        import ast
        en = json.loads((ROOT / "desktop/en.json").read_text())
        tree = ast.parse((ROOT / "packaging/klart-install").read_text())
        fixed = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and node.exc.args:
                arg = node.exc.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    fixed.add(arg.value)
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "say" and node.args:
                arg = node.args[0]
                if isinstance(arg, ast.Constant) and str(arg.value).startswith("FEL "):
                    fixed.add(arg.value[4:])
        self.assertGreaterEqual(len(fixed), 4)
        for text in fixed:
            self.assertIn(text, en)
        self.assertIn('T(error) if error', (ROOT / "desktop/installerapp.py").read_text())

