from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
import os
import runpy
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "live/config"
INC = LIVE / "includes.chroot"
LAB = INC / "etc/xdg/labwc"
K = runpy.run_path(str(INC / "usr/local/bin/klart"))


class Desktop(TestCase):
    def test_keys(self):
        bindings = ET.parse(LAB / "rc.xml").findall("keyboard/keybind")
        keys = [b.get("key") for b in bindings]
        self.assertEqual(len(keys), len(set(keys)))
        for key in ["W-space", "W-e", "W-t", "W-n", "W-s", "A-Tab", "A-F4"]:
            self.assertIn(key, keys)
        self.assertTrue(all(b.find("action") is not None for b in bindings))

    def test_menu(self):
        root = ET.parse(LAB / "menu.xml").find("./menu[@id='root-menu']")
        labels = [i.get("label") for i in root.findall("item")]
        self.assertEqual(labels[0], "Sök …")
        for text in ("Processor", "Minne", "Temperatur", "Diagnostik"):
            self.assertNotIn(text, " ".join(labels))
        # With only Stäng on the title bar, the window menu (right-click on the title) has the rest,
        # in Swedish, with the keys that do the same.
        client = ET.parse(LAB / "menu.xml").find("./menu[@id='client-menu']")
        actions = [i.find("action").get("name") for i in client.findall("item")]
        self.assertEqual(actions, ["Iconify", "ToggleMaximize", "ToggleFullscreen", "ToggleAlwaysOnTop", "Close"])
        self.assertTrue(client.findall("item")[0].get("label").startswith("Minimera"))

    def test_switching_goes_to_klart_and_windows_keep_their_size(self):
        rc = ET.parse(LAB / "rc.xml")
        self.assertEqual(rc.findall("regions/region"), [])
        self.assertEqual(rc.findtext("placement/policy"), "center")  # New windows in the middle, as Wayfire.
        keys = {k.get("key"): [a.get("command") or a.get("name") for a in k.findall("action")]
                for k in rc.findall("keyboard/keybind")}
        bus = "busctl --user call se.klart.Workspace /se/klart/Workspace org.gtk.Actions Activate sava{sv} "
        self.assertEqual(keys["A-Tab"], [bus + "switch 1 i 1 0"])
        self.assertEqual(keys["A-S-Tab"], [bus + "switch 1 i 0 0"])
        for n in range(1, 10):
            self.assertEqual(keys[f"W-{n}"], [bus + f"window 1 i {n} 0"])
        self.assertEqual(keys["W-t"], [bus.replace("call", "--timeout=2 call").join(("sh -c '", "open 1 as 1 terminal 0 || klart terminal'"))])
        self.assertEqual(keys["W-Left"], ["SnapToEdge"])
        self.assertNotIn("W-S-f", keys)
        fonts = {f.get("place"): f.get("name") for f in rc.findall("theme/font")}
        self.assertEqual(set(fonts.values()), {"Inter"})

    def test_fonts_are_inter_and_jetbrains_mono(self):
        conf = (LIVE / "includes.chroot/etc/fonts/conf.d/60-klart.conf").read_text()
        ET.fromstring(conf.split("?>", 1)[1].split("]>", 0)[0].replace(
            '<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">', ""))
        self.assertIn("<family>Inter</family>", conf)
        self.assertIn("<family>JetBrains Mono</family>", conf)
        self.assertIn("font=JetBrains Mono:size=11,", (ROOT / "desktop/foot.ini").read_text())
        # foot and fuzzel own /etc/xdg/foot and /etc/xdg/fuzzel, so KLART must not ship files there.
        self.assertFalse((LIVE / "includes.chroot/etc/xdg/foot").exists())
        self.assertFalse((LIVE / "includes.chroot/etc/xdg/fuzzel").exists())
        packages = (LIVE / "package-lists/klart.list.chroot").read_text().split()
        for package in ("fonts-inter", "fonts-jetbrains-mono", "wlr-randr"):
            self.assertIn(package, packages)

    def test_firmware_is_chosen_by_hand(self):
        build = (ROOT / "scripts/build").read_text()
        self.assertIn("--firmware-chroot false --firmware-binary false", build)
        chosen = [l for l in (LIVE / "package-lists/firmware.list.chroot").read_text().splitlines()
                  if l and not l.startswith("#")]
        for needed in ("firmware-iwlwifi", "firmware-amd-graphics", "firmware-intel-graphics",
                       "firmware-realtek", "firmware-sof-signed", "intel-microcode", "amd64-microcode"):
            self.assertIn(needed, chosen)
        for server in ("firmware-netronome", "firmware-marvell-prestera", "firmware-qlogic", "firmware-linux"):
            self.assertNotIn(server, chosen)
        pins = (LIVE / "archives/klart.pref.chroot").read_text()
        self.assertIn("Package: firmware-marvell-prestera\nPin: release *\nPin-Priority: -1", pins)

    def test_build_target(self):
        script = (ROOT / "scripts/build").read_text()
        for option in ("--distribution trixie", "--architecture amd64",
                       "--binary-image iso-hybrid", "--debian-installer live"):
            self.assertIn(option, script)
        self.assertFalse((LIVE / "binary_debian-installer/preseed.cfg").exists())

    def test_dependencies(self):
        packages = set((LIVE / "package-lists/klart.list.chroot").read_text().split())
        self.assertTrue({"labwc", "foot", "fuzzel", "python3-gi", "udisks2",
                         "mypaint", "pencil2d", "pitivi"} <= packages)
        # The live system's parts only in the live image, so the installers take them away.
        self.assertIn("live-config-systemd", (LIVE / "package-lists/live.list.chroot_live").read_text().split())
        self.assertNotIn("geany", packages)  # VSCodium is KLART's code editor (scripts/codium-deb).
        self.assertIn("codium-deb", (ROOT / "scripts/build").read_text())
        self.assertNotIn("zim", packages)
        self.assertFalse({"thunar", "mousepad"} & packages)

    def test_no_automatic_root_session(self):
        profile = (INC / "etc/profile.d/klart.sh").read_text()
        self.assertIn('$(id -u)" != 0', profile)
        self.assertIn("/dev/tty1", profile)

    def test_note_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notes/note.txt"
            for value in ("första", "Åäö\nNy rad", ""):
                K["save_note"](path, value)
                self.assertEqual(path.read_text(), value)
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_failed_replace_does_not_destroy_last_saved_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scratch.txt"
            K["save_note"](path, "ÅÄÖ")
            with patch("os.replace", side_effect=OSError("save failed")):
                with self.assertRaises(OSError):
                    K["save_note"](path, "new text")
            self.assertEqual(path.read_text(encoding="utf-8"), "ÅÄÖ")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".hidden").mkdir()
            (root / ".hidden/private").touch()
            (root / "en fil; $(test)").touch()
            (root / "bad\nname").touch()
            (root / "länk").symlink_to(root / ".hidden/private")
            items = dict(K["file_entries"](root))
            self.assertEqual(items, {"en fil; $(test)  ·  hem": ("xdg-open", str(root / "en fil; $(test)"))})
            self.assertFalse(list(K["file_entries"](root, 1)))

    def test_selection(self):
        for output, code, expected in [("Sök\n", 0, "Sök"), ("Sök\n", 1, None),
                                       ("rm -rf x", 0, None), ("", 1, None)]:
            def fake(*args, **kwargs):
                return SimpleNamespace(returncode=code, stdout=output)
            # look() reads this computer's settings and turns palette to its theme for every later test.
            with patch.dict(K["choose"].__globals__, look=lambda *_: []):
                self.assertEqual(K["choose"](["Sök"], "Titel", fake), expected)

    def test_power_needs_confirmation(self):
        main = K["main"]
        with patch("subprocess.call") as call:
            for reply in ("Avbryt", None, "Stäng av"):
                answers = iter(["Stäng av", reply])
                with patch.dict(main.__globals__, T=str,  # Swedish, whatever this computer speaks.
                                choose=lambda *args, **kw: next(answers)):
                    main("power")
            call.assert_called_once_with(("systemctl", "poweroff"))

    def test_invalid_action(self):
        self.assertEqual(K["main"]("unknown"), 2)

    def test_live_lock_does_not_trap_user(self):
        main = K["main"]
        with patch.object(Path, "is_dir", return_value=True), patch("subprocess.call") as call:
            with patch.dict(main.__globals__, choose=lambda *args: None):
                self.assertEqual(main("lock"), 0)
                call.assert_not_called()

    def test_installed_lock(self):
        with patch.object(Path, "is_dir", return_value=False), patch("subprocess.call") as call:
            K["main"]("lock")
            args = call.call_args[0][0]
            self.assertEqual(args[:3], ["swaylock", "-c", "181c1e"])
            self.assertIn("--font", args)


class IsoCheck(TestCase):
    def test_required_programs_are_in_the_package_lists(self):
        """check-iso must not demand a program that the package lists no longer install."""
        import re
        check = (ROOT / "scripts/check-iso").read_text()
        packages = set((LIVE / "package-lists/klart.list.chroot").read_text().split())
        unwanted = set(re.search(r"polkit-kde-agent-1 ([^;]+); do", check).group(1).split())
        for group in re.findall(r"usr/bin/\{([^}]+)\}", check):
            for program in group.split(","):
                self.assertNotIn(program, unwanted, program)
        for program in unwanted:
            self.assertNotIn(program, packages)


class Start(TestCase):
    """Step 8: boot waits for nothing the desktop does not need, and idle stays small."""
    def test_on_demand_services_are_disabled_in_the_image(self):
        hook = (LIVE / "hooks/normal/9100-klart-start.hook.chroot")
        text = hook.read_text()
        self.assertTrue(hook.stat().st_mode & 0o111)
        for unit in ("NetworkManager-wait-online.service", "avahi-daemon.service", "udisks2.service",
                     "blueman-mechanism.service", "cups.service", "cups-browsed.service"):
            self.assertIn(unit, text)
        for unit in ("avahi-daemon.socket", "cups.socket"):
            self.assertIn(unit, text)
        check = (ROOT / "scripts/check-iso").read_text()
        self.assertIn("NetworkManager-wait-online networking avahi-daemon udisks2", check)

    def test_modemmanager_stays_out_and_the_log_stays_small(self):
        pins = (LIVE / "archives/klart.pref.chroot").read_text()
        self.assertIn("Package: modemmanager\nPin: release *\nPin-Priority: -1", pins)
        # SciPy (and the C compiler it recommends) and an English speech model: the ISO fits in one file.
        for package in ("python3-scipy", "pocketsphinx-en-us", "python3-smbc", "yt-dlp", "x11-xserver-utils"):
            self.assertIn(f"Package: {package}\nPin: release *\nPin-Priority: -1", pins)
            self.assertIn(package, (ROOT / "scripts/check-iso").read_text())
        # The installer adds GRUB after the image hook ran, so its boot note is masked instead.
        self.assertEqual(os.readlink(INC / "etc/systemd/system/grub-common.service"), "/dev/null")
        self.assertIn("GRUB_TIMEOUT=2", (INC / "etc/default/grub.d/klart.cfg").read_text())
        journal = (INC / "etc/systemd/journald.conf.d/klart.conf").read_text()
        self.assertIn("RuntimeMaxUse=48M", journal)

    def test_launcher_hands_over_instead_of_waiting(self):
        source = (INC / "usr/local/bin/klart").read_text()
        self.assertIn("os.execv(command[0], command)", source)
        self.assertNotIn('subprocess.call(["/usr/bin/python3"', source)

    def test_desktop_loads_the_file_windows_only_when_one_opens(self):
        source = (ROOT / "desktop/ui.py").read_text()
        top = [line for line in source.splitlines() if line.startswith(("import ", "from "))]
        self.assertFalse(any("explorer" in line or "folder" in line for line in top), top)


class Slim(TestCase):
    """The image leaves out what nobody reads: other languages, documentation, apt's indices."""
    HOOK = LIVE / "hooks/normal/9200-klart-smal.hook.chroot"

    def tree(self, root):
        files = ["usr/share/doc/a/copyright", "usr/share/doc/a/changelog.Debian.gz", "usr/share/doc/a/README",
                 "usr/share/doc/a/examples/x.py", "usr/share/doc/b/LICENSE.txt", "usr/share/doc/b/COPYING",
                 "usr/share/doc/b/NOTICE", "usr/share/locale/locale.alias",
                 "usr/share/locale/sv/LC_MESSAGES/gtk30.mo", "usr/share/locale/en_GB/LC_MESSAGES/gtk30.mo",
                 "usr/share/locale/en@quot/LC_MESSAGES/x.mo", "usr/share/locale/de/LC_MESSAGES/gtk30.mo",
                 "usr/share/locale/pt_BR/LC_MESSAGES/x.mo", "usr/share/locale/sr@latin/LC_MESSAGES/x.mo",
                 "usr/share/locale/ast/LC_MESSAGES/x.mo", "usr/share/man/man1/ls.1.gz", "usr/share/man/de/man1/ls.1.gz",
                 "usr/share/man/sv/man1/ls.1.gz", "usr/share/help/C/a/index.page", "usr/share/help/de/a/index.page",
                 "usr/share/help/sv/a/index.page", "usr/share/codium/locales/en-US.pak",
                 "usr/share/codium/locales/sv.pak", "usr/share/codium/locales/de.pak",
                 "usr/share/qt5/translations/qtbase_sv.qm", "usr/share/qt5/translations/qtbase_de.qm",
                 "usr/share/qt5/translations/qt_en.qm"]
        for name in files:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text("x")

    def test_hook_keeps_licenses_swedish_and_english(self):
        import subprocess
        self.assertTrue(self.HOOK.stat().st_mode & 0o111)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.tree(root)
            script = self.HOOK.read_text().replace("/usr/share", f"{root}/usr/share")
            subprocess.run(["sh", "-c", script], check=True)
            left = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
        self.assertEqual(left, {
            "usr/share/doc/a/copyright", "usr/share/doc/b/LICENSE.txt", "usr/share/doc/b/COPYING",
            "usr/share/doc/b/NOTICE", "usr/share/locale/locale.alias", "usr/share/locale/sv/LC_MESSAGES/gtk30.mo",
            "usr/share/locale/en_GB/LC_MESSAGES/gtk30.mo", "usr/share/locale/en@quot/LC_MESSAGES/x.mo",
            "usr/share/man/man1/ls.1.gz", "usr/share/man/sv/man1/ls.1.gz", "usr/share/help/C/a/index.page",
            "usr/share/help/sv/a/index.page", "usr/share/codium/locales/en-US.pak", "usr/share/codium/locales/sv.pak",
            "usr/share/qt5/translations/qtbase_sv.qm", "usr/share/qt5/translations/qt_en.qm"})

    def test_installer_languages_are_the_ones_kept(self):
        import importlib, sys
        sys.path.insert(0, str(ROOT / "desktop"))
        installer = importlib.import_module("installer")
        self.assertEqual({code.split("_")[0] for code, _ in installer.LANGUAGES}, {"sv", "en"})

    def test_apt_indices_stay_out_and_check_iso_proves_it(self):
        excludes = (LIVE / "rootfs/excludes").read_text().split()
        self.assertEqual(excludes, ["var/lib/apt/lists/*_*", "var/cache/apt/*.bin"])
        # The store, klart-program and unattended-upgrades run apt-get update before they install.
        self.assertIn('sudo apt-get update && "$@"', (ROOT / "desktop/catalog.py").read_text())
        check = (ROOT / "scripts/check-iso").read_text()
        self.assertIn("apt's indices are in the image", check)
        self.assertIn("usr/share/doc/base-files/copyright", check)
        self.assertIn("usr/share/locale/sv/LC_MESSAGES/gtk30.mo", check)


class TestList(TestCase):
    """The checklist for trying KLART on a real computer, in Dokument from the first start."""

    def test_the_list_is_in_dokument_for_this_version(self):
        path = INC / "etc/skel/Dokument/KLART-testlista.md"
        text = path.read_text()
        version = (ROOT / "packaging/VERSION").read_text().strip()  # 0.5.0~alpha20
        major, minor = version.split("~")[0].split(".")[:2]
        alfa = version.split("~alpha")[1]
        self.assertIn(f"KLART OS {major}.{minor} · Alfa {alfa}", text.splitlines()[0])
        self.assertIn("- [ ] ", text)
        self.assertIn("## Fynd", text)
        # What CI cannot try: glass, a phone over USB, the laptop's keys, sleep.
        for part in ("Frostat glas", "flutter devices", "Ljusstyrkan", "Viloläge", "sha256sum"):
            self.assertIn(part, text)
        self.assertIn("etc/skel/Dokument/KLART-testlista.md", (ROOT / "scripts/check-iso").read_text())
