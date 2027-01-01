from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
D = runpy.run_path(str(ROOT / "scripts/desktop-deb"))
sys.path.insert(0, str(ROOT / "desktop"))
import expert  # noqa: E402


class DesktopPackage(TestCase):
    def test_build_and_extract(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            version = (ROOT / "packaging/VERSION").read_text().strip()
            deb = D["build"](version, out)
            subprocess.run(["sha256sum", "-c", deb.name + ".sha256"], cwd=out, check=True)
            stage = out / "check"
            subprocess.run(["dpkg-deb", "-R", deb, stage], check=True)
            paths = {str(f.relative_to(stage)) for f in stage.rglob("*") if f.is_file()}
            vendor = {"usr/share/klart/vendor/emu/emu/" + str(p.relative_to(ROOT / "vendor/emu/emu"))
                      for p in (ROOT / "vendor/emu/emu").rglob("*.py")} | {"usr/share/klart/vendor/emu/config.example.toml"}
            self.assertIn("usr/share/klart/vendor/emu/emu/ui/gtk.py", vendor)
            self.assertEqual(paths, {*D["CONF"], *D["THEMES"], *D["EXTRA"], *D["SAME"], *("usr/share/klart/" + name for name in D["ASSETS"]), "DEBIAN/conffiles", "DEBIAN/control", "DEBIAN/postinst", "DEBIAN/prerm", "DEBIAN/postrm", "DEBIAN/triggers", "usr/bin/klart", "usr/bin/klart-session", "usr/bin/klart-vakt", *vendor,
                                 "usr/share/geany/colorschemes/klart.conf", "usr/share/geany/colorschemes/klart-mork.conf",
                                 *(D["CODIUM_THEME"] + "/" + name for name in ("package.json", "themes/dag.json", "themes/natt.json")),
                                 *("usr/share/klart/godot/" + name for name in ("godot.desktop", "godot.svg", "LOGO-LICENSE.txt")),
                         "usr/share/klart/unity/unityhub.asc", *("usr/share/klart/spark/" + name for name in ("klart-unity-spark", "spark.desktop", "spark.svg")),
                         *("usr/share/klart/flutter/" + name for name in ("klart-flutter", "flutter.desktop", "flutter.svg")),
                         *("usr/share/klart/flow/" + name for name in ("klart-flow", "flow.desktop", "flow.svg",
                                                                       "core.py", "main.py", "gui.py", "libflow.so", "flow.c.sha256")),
                         "usr/share/klart/KLART-testlista.md", *("usr/share/klart/kunskap/" + Path(name).name for name in expert.DOCS),
                         "usr/share/klart/en/labwc/menu.xml", "usr/share/klart/issue"})
            english_menu = (stage / "usr/share/klart/en/labwc/menu.xml").read_text()
            self.assertIn('label="Close · Alt + F4"', english_menu)
            self.assertNotRegex(english_menu.split("-->")[-1], r'label="[^"]*[åäöÅÄÖ]')
            # The login on screen 1: KLART's colours, and only for screen 1 of an installed KLART.
            issue = (stage / "usr/share/klart/issue").read_text()
            self.assertIn("\\e]P0181c1e", issue)
            self.assertIn("KLART OS", issue)
            getty = (stage / "usr/lib/systemd/system/getty@.service.d/00-klart.conf").read_text()
            self.assertIn("--issue-file /usr/share/klart/issue", getty)
            self.assertIn("\nExecStart=\n", getty)  # Debian's own line is replaced, not doubled.
            # The live system's automatic login comes after this file and wins there.
            self.assertLess("00-klart.conf", "live-config_autologin.conf")
            self.assertLess("00-klart.conf", "autologin.conf")
            # Compressed memory before the swap file: one line to the kernel, at start, and no service.
            memory = (stage / "usr/lib/tmpfiles.d/klart-minne.conf").read_text()
            orders = [line.split() for line in memory.splitlines() if line and not line.startswith("#")]
            self.assertEqual(orders, [["w-", "/sys/module/zswap/parameters/enabled", "-", "-", "-", "-", "Y"]])
            import json
            manifest = json.loads((stage / D["CODIUM_THEME"] / "package.json").read_text())
            self.assertEqual([t["label"] for t in manifest["contributes"]["themes"]], ["KLART Dag", "KLART Natt"])
            for theme in manifest["contributes"]["themes"]:
                data = json.loads((stage / D["CODIUM_THEME"] / theme["path"]).read_text())
                self.assertEqual(data["name"], theme["label"])
            control = (stage / "DEBIAN/control").read_text()
            # VSCodium comes on the ISO, not as a dependency: an installed KLART without it must still update.
            self.assertNotIn("codium", control)
            self.assertEqual(set((stage / "DEBIAN/conffiles").read_text().splitlines()),
                             {"/" + name for name in D["CONF"]})
            self.assertIn(f"Version: {version}\n", (stage / "DEBIAN/control").read_text())
            # Compiled once on install, removed before the files go: python3 -B never writes them.
            self.assertIn("python3 -m compileall -q -j 0 /usr/share/klart", (stage / "DEBIAN/postinst").read_text())
            self.assertIn("-name __pycache__", (stage / "DEBIAN/prerm").read_text())
            for script in ("postinst", "prerm", "postrm"):
                self.assertEqual((stage / "DEBIAN" / script).stat().st_mode & 0o777, 0o755)
                subprocess.run(["sh", "-n", stage / "DEBIAN" / script], check=True)
            self.assertEqual((stage / "usr/bin/klart").read_bytes(),
                             (D["BASE"] / "usr/local/bin/klart").read_bytes())
            for f in ("usr/bin/klart", "etc/xdg/labwc/autostart", "usr/sbin/klart-update", "usr/bin/klart-hardware",
                      "usr/bin/klart-spela", "usr/bin/emu"):
                self.assertEqual((stage / f).stat().st_mode & 0o777, 0o755)

    def test_reject_invalid_version(self):
        for version in ("", "1/../../oops", "1\nDepends: evil"):
            with self.assertRaises(ValueError):
                D["build"](version, ROOT)

    def test_the_clock_follows_the_network(self):
        # Without time sync an old computer's clock drifts and every HTTPS page fails (HP Pavilion).
        self.assertIn("systemd-timesyncd", D["DEPENDS"].split(", "))
        listed = (ROOT / "live/config/package-lists/klart.list.chroot").read_text().split()
        self.assertIn("systemd-timesyncd", listed)
        hook = (ROOT / "live/config/hooks/normal/9100-klart-start.hook.chroot").read_text()
        self.assertNotIn("systemd-timesyncd", hook, "the start hook must not switch time sync off")

    def test_theme_and_office_assets(self):
        import xml.etree.ElementTree as ET
        tree = ET.parse(ROOT / "applications/klart.xcd")
        self.assertEqual(tree.findtext(".//prop/value"), "sifr")
        for theme in ("gtk.css", "gtk-dark.css"):
            self.assertIn('@import url("chrome.css")', (ROOT / "applications" / theme).read_text())
        self.assertIn("applications:/src/applications:ro", (ROOT / "Makefile").read_text())

    def test_every_module_the_package_imports_is_in_the_package(self):
        # backdrop.py was imported by ui.py but missing here: the desktop stopped at start on an
        # installed computer, while CI, which runs from the source tree, never saw it.
        import ast
        import runpy
        assets = set(runpy.run_path(str(ROOT / "scripts/desktop-deb"), run_name="desktop_deb_test")["ASSETS"])
        own = {path.stem for path in (ROOT / "desktop").glob("*.py")}
        missing = set()
        sources = [ROOT / "desktop" / a for a in sorted(assets) if a.endswith(".py")]
        sources += [ROOT / "live/config/includes.chroot/usr/local/bin/klart"]
        sources += [ROOT / "packaging" / n for n in ("klart-ai", "klart-matning", "klart-spela", "klart-update")]
        for path in sources:
            name = path.name
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else \
                    [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
                missing |= {f"{name} imports {module}" for module in names
                            if module in own and module + ".py" not in assets}
        self.assertEqual(sorted(missing), [])

    def test_the_iso_build_sees_every_file_the_package_copies(self):
        # The ISO is built in a container that only sees what the Makefile mounts under /src.
        # Without docs/ and README.md there, KLART-hjälpen's knowledge stopped the build.
        make = (ROOT / "Makefile").read_text()
        mounted = re.findall(r'\$\(CURDIR\)/([^:"]+):/src/', make)
        for name in expert.DOCS:
            self.assertTrue(any(name == m or name.startswith(m + "/") for m in mounted), name)
        update = (ROOT / ".github/workflows/desktop.yml").read_text()
        self.assertIn("'docs/**'", update)
        self.assertIn("'README.md'", update)
        for name in ("libreoffice-writer", "libreoffice-calc", "libreoffice-style-sifr",
                     "libreoffice-gtk3", "libreoffice-l10n-sv"):
            self.assertIn(name, D["DEPENDS"].split(", "))
            self.assertIn(name, (ROOT / "scripts/check-iso").read_text())
