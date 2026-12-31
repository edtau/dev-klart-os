"""KLART OS by its own name: os-release (packaging/namn), the start menus (scripts/boot-menu), GRUB's
menu on an installed computer, and no other system's name in the interface."""
import json
from pathlib import Path
import runpy
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
B = runpy.run_path(str(ROOT / "scripts/boot-menu"))
BASE = """PRETTY_NAME="Debian GNU/Linux 13 (trixie)"
NAME="Debian GNU/Linux"
VERSION_ID="13"
VERSION="13 (trixie)"
VERSION_CODENAME=trixie
DEBIAN_VERSION_FULL=13.8
ID=debian
HOME_URL="https://www.debian.org/"
SUPPORT_URL="https://www.debian.org/support"
BUG_REPORT_URL="https://bugs.debian.org/"
"""
# live-build's own menus, shortened (bootloaders/ in live-build 20250505).
MENUS = {
    "syslinux_common/menu.cfg": "menu hshift 0\nmenu title Boot menu\a\ninclude stdmenu.cfg\nmenu begin utilities\n"
                                "\tmenu label ^Utilities\n\tmenu title Utilities\n\tlabel mainmenu\n\t\tmenu label ^Back..\nmenu end\n",
    "syslinux_common/live.cfg.in": "label live-@FLAVOUR@\n\tmenu label ^Live system (@FLAVOUR@)\n\tmenu default\n\tlinux @LINUX@\n"
                                   "\tappend @APPEND_LIVE@\n\nlabel live-@FLAVOUR@-failsafe\n\tmenu label Live system (@FLAVOUR@ fail-safe mode)\n",
    "syslinux_common/stdmenu.cfg": "menu background splash.png\nmenu color sel\t\t* #ffffffff #76a1d0ff *\n"
                                   "menu color hotsel\t1;7;37;40 #ffffffff #76a1d0ff *\n"
                                   "menu tabmsg Press ENTER to boot or TAB to edit a menu entry\n",
    "grub-pc/grub.cfg": "source /boot/grub/config.cfg\n\n# Live boot\n@LINUX_LIVE@\n\n# menuentry \"Alternate live boot\" {\n"
                        "submenu 'Advanced install options ...' --hotkey=a {\n\tsource /boot/grub/theme.cfg\n}\n"
                        "submenu 'Utilities...' --hotkey=u {\n\t\tmenuentry \"UEFI Firmware Settings\" --hotkey=f {\n\t\t}\n}\n",
    "grub-pc/live-theme/theme.txt": 'title-text: "Live Boot Menu with GRUB"\n+ label {\n text = "@KEYMAP_SHORT@"\n}\n+ boot_menu {\n'
                                    '        item_color = "#a8a8a8"\n        selected_item_color= "#ffffff"\n}\n'
                                    '+ progress_bar {\n text = "@TIMEOUT_NOTIFICATION_LONG@"\n}\n',
}


class OsRelease(unittest.TestCase):
    def test_the_name_is_klarts_and_the_base_is_still_known(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "usr/lib").mkdir(parents=True)
            (root / "etc").mkdir()
            (root / "usr/lib/os-release").write_text(BASE)
            (root / "etc/os-release").symlink_to("../usr/lib/os-release")  # As the base system has it.
            for _again in range(2):  # Also after an update of KLART, on its own file.
                subprocess.run(["sh", str(ROOT / "packaging/namn"), tmp], check=True)
                named = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', (root / "etc/os-release").read_text(), re.M))
                self.assertEqual((named["NAME"], named["PRETTY_NAME"]), ("KLART OS", "KLART OS"))
                for key in ("HOME_URL", "SUPPORT_URL", "BUG_REPORT_URL"):
                    self.assertNotIn("debian", named[key])
                # unattended-upgrades asks for the codename, other programs' installers for the ID.
                self.assertEqual((named["ID"], named["VERSION_ID"], named["VERSION_CODENAME"]), ("debian", "13", "trixie"))
            self.assertEqual((root / "usr/lib/os-release").read_text(), BASE)  # The base's own is not touched.
            self.assertEqual((root / "etc/os-release").stat().st_mode & 0o777, 0o644)
            self.assertEqual(sorted(p.name for p in (root / "etc").iterdir()), ["os-release"])

    def test_the_package_names_the_computer_and_gives_it_back(self):
        deb = runpy.run_path(str(ROOT / "scripts/desktop-deb"))
        self.assertIn("configure|triggered) /usr/lib/klart/namn", deb["POSTINST"])
        self.assertEqual(deb["TRIGGERS"], "interest-noawait /usr/lib/os-release\n")
        self.assertIn("ln -sfn ../usr/lib/os-release /etc/os-release", deb["POSTRM"])
        self.assertIn('if [ "$1" = remove ]', deb["POSTRM"])  # Not on an update or a rollback.


class StartMenu(unittest.TestCase):
    def build(self, menus=MENUS):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source, out = Path(tmp.name) / "in", Path(tmp.name) / "out"
        for name, text in menus.items():
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            (source / name).write_text(text)
        B["build"](source, out)
        return out

    def test_every_title_is_klarts_and_what_starts_is_the_same(self):
        out = self.build()
        live = (out / "syslinux_common/live.cfg.in").read_text(encoding="cp437")
        self.assertIn("\tmenu label ^KLART OS\n\tmenu default\n\tlinux @LINUX@\n\tappend @APPEND_LIVE@\n", live)
        self.assertIn("menu label KLART OS, ^reservstart", live)
        self.assertIn("menu title Startmeny\a\n", (out / "syslinux_common/menu.cfg").read_text(encoding="cp437"))
        std = (out / "syslinux_common/stdmenu.cfg").read_bytes()
        self.assertIn("Tab ändrar den.".encode("cp437"), std)  # The letters syslinux draws with.
        grub = (out / "grub-pc/grub.cfg").read_text()
        self.assertLess(grub.index('menuentry "KLART OS" '), grub.index('menuentry "KLART OS, reservstart" '))
        self.assertIn("linux\t@KERNEL_LIVE@ @APPEND_LIVE@\n", grub)
        self.assertNotIn("@LINUX_LIVE@", grub)
        self.assertIn('submenu "Verktyg ..." --hotkey=u {', grub)
        self.assertIn('title-text: ""', (out / "grub-pc/live-theme/theme.txt").read_text())
        shown = re.sub(r"(?m)^#.*$", "", "".join(p.read_bytes().decode("latin-1") for p in out.rglob("*") if p.is_file()))
        self.assertNotRegex(shown, "Debian|Live system|installer|Boot menu")
        self.assertIn(">KLART OS</text>", (out / "splash.svg").read_text())

    def test_a_title_it_does_not_know_stops_the_build(self):
        with self.assertRaises(SystemExit):
            self.build({**MENUS, "grub-pc/new.cfg": "menuentry 'Something new' {\n}\n"})
        with self.assertRaises(SystemExit):
            self.build({**MENUS, "grub-pc/grub.cfg": "source /boot/grub/config.cfg\n"})

    def test_the_build_uses_it(self):
        build = (ROOT / "scripts/build").read_text()
        self.assertIn("scripts/boot-menu /usr/share/live/build/bootloaders config/bootloaders", build)
        self.assertIn("hostname=klart user-fullname=KLART", build)

    def test_an_installed_computers_menu_says_klart_and_the_efi_folder_stays(self):
        config = ROOT / "live/config/includes.chroot/etc/default/grub.d/klart.cfg"
        with tempfile.TemporaryDirectory() as tmp:
            for name, expected in (("grub-mkconfig", "KLART OS"), ("grub-efi-amd64.postinst", "Debian")):
                script = Path(tmp) / name
                script.write_text(f'. "{config}"\nprintf %s "$GRUB_DISTRIBUTOR"\n')
                self.assertEqual(subprocess.run(["sh", str(script)], capture_output=True, text=True).stdout, expected)


class Interface(unittest.TestCase):
    def test_no_window_says_debian(self):
        """The interface's texts are the language file's keys. What is written for the one who
        develops KLART (health.claude_prompt) names the base system: it has to. So does what the AI is told
        (expert.SYSTEM), which no one sees."""
        texts = json.loads((ROOT / "desktop/en.json").read_text())
        named = [sv for sv, en in texts.items() if "debian" in (sv + en).lower()]
        self.assertEqual(sorted(text[:40] for text in named),
                         ["Du arbetar i förrådet edtau/dev-klart-os", "Du är KLART-hjälpen för KLART OS, som by"])


if __name__ == "__main__":
    unittest.main()
