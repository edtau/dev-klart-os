from pathlib import Path
import runpy
import tempfile
from unittest import TestCase

D = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/inventory"))


class Inventory(TestCase):
    def test_only_installed_and_no_description_continuations(self):
        data = ("Package: a\nStatus: deinstall ok config-files\n\n"
                "Package: b\nStatus: hold ok installed\nVersion: 1:4.0\n Version: fake\n")
        self.assertEqual(list(D["packages"](data)), [("b", "1:4.0", "", "", "")])

    def test_commands_and_localized_linked_entry(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            apps = root / "usr/share/applications"
            apps.mkdir(parents=True)
            (root / "example").write_text("[Desktop Entry]\nType=Application\nName=File\nName[sv]=Fil\nExec=go %U\nNoDisplay=true\n")
            (apps / "go.desktop").symlink_to("/example")
            self.assertEqual(list(D["entries"](root)), [("go.desktop","Fil","go %U","NoDisplay=true")])
            folder = root / "usr/bin"
            folder.mkdir()
            (folder / "test").write_text("data")
            (folder / "editor").symlink_to("/etc/alternatives/editor")
            self.assertEqual(list(D["commands"](root)), [("/usr/bin/editor","/etc/alternatives/editor")])
            (folder / "test").chmod(0o755)
            self.assertEqual(len(list(D["commands"](root))), 2)
