from pathlib import Path
import tempfile
import runpy
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))  # model.py imports lang.
M = runpy.run_path(str(ROOT / "desktop/model.py"))


class Workspace(unittest.TestCase):
    def test_names_in_the_order_a_person_sorts_them(self):
        names = ["Öl", "ärta", "Ål", "sida 10", "Sida 2", "Éclair", "eka", "zebra", "2024", "7", "bild9.png", "bild10.png"]
        self.assertEqual(sorted(names, key=M["natural"]),
                         ["7", "2024", "bild9.png", "bild10.png", "Éclair", "eka", "Sida 2", "sida 10", "zebra",
                          "Ål", "ärta", "Öl"])
        self.assertEqual(sorted(["A\u030al", "Ärta"], key=M["natural"]), ["A\u030al", "Ärta"])  # å in two parts, from a Mac.
        self.assertEqual(M["natural"](""), "")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_isolated_tabs_and_forward_branch(self):
        first = M["History"](self.root)
        second = M["History"](self.root)
        first.go(self.root / "Bilder")
        self.assertEqual(second.path, self.root)
        first.go(self.root, -1)
        first.go(self.root / "Musik")
        with self.assertRaises(IndexError):
            first.go(self.root / "Bilder", 1)
        self.assertEqual(first.path, self.root / "Musik")
        first.go(self.root, -1)
        self.assertEqual(first.path, self.root)

    def test_bounded_history(self):
        h = M["History"](self.root)
        for i in range(120):
            h.go(self.root / str(i))
        self.assertEqual(len(h.paths), 100)
        self.assertEqual(h.path, self.root / "119")

    def test_directories_first_hidden_files_and_broken_symlink(self):
        (self.root / "Zebra").mkdir()
        (self.root / "ÅÄÖ.txt").write_text("Sverige")
        (self.root / ".token").touch()
        (self.root / "broken").symlink_to("missing")
        rows = M["read_folder"](self.root, False)
        self.assertEqual([r[1] for r in rows], ["folder", "link", "file"])
        self.assertEqual(M["visible"](rows, " åäö ")[0][0], "ÅÄÖ.txt")
        self.assertEqual(len(M["read_folder"](self.root, True)), 4)
        self.assertFalse(M["visible"](rows, "no match"))

    def test_reject_escape_and_collisions(self):
        for name in ("", " ", ".", "..", "a/b", "/etc", "\x00"):
            with self.assertRaises(ValueError):
                M["child"](self.root, name)
        for name in ("a", "b"):
            path = self.root / name
            if name == "a":
                path.touch()
            else:
                path.symlink_to("missing")
            with self.assertRaises(FileExistsError):
                M["child"](self.root, name)
        self.assertEqual(M["child"](self.root, "$(id); test").name, "$(id); test")

    def test_preferences_persist_privately(self):
        path = self.root / "prefs/settings.json"
        prefs = M["Preferences"](path)
        prefs.change(dark=True, wallpaper="/Bilder/Sjö.png", titles=False)
        self.assertEqual(M["Preferences"](path).values, prefs.values)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(ValueError):
            prefs.change(dark="false")
        self.assertTrue(prefs.values["dark"])

    def test_preferences_io_error(self):
        path = self.root / "prefs/settings.json"
        prefs = M["Preferences"](path)
        prefs.change(dark=True)
        with patch("os.replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                prefs.change(dark=False)
        self.assertTrue(prefs.values["dark"])
        self.assertTrue(M["Preferences"](path).values["dark"])
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_bad_preferences(self):
        path = self.root / "prefs"
        for data in ("{", "[]", '{"dark": 1, "wallpaper":42, "unsafe":"value"}'):
            path.write_text(data)
            self.assertEqual(M["Preferences"](path).values, M["DEFAULTS"])

    def test_launcher_routes_only_listed_desktop_actions(self):
        launch = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))["main"]
        call = Mock(return_value=0)
        with patch.dict(launch.__globals__, hand_over=call, ask_desktop=lambda *args: False):
            for action in ("settings", "apps", "files", "desktop"):
                self.assertEqual(launch(action), 0)
                call.assert_called_with(["/usr/bin/python3", "-B", "/usr/share/klart/ui.py", action])
            for gone in ("focus", "layout", "files; echo"):
                self.assertEqual(launch(gone), 2)
            self.assertEqual(call.call_count, 4)

    def test_a_running_desktop_opens_the_page_without_a_second_gtk(self):
        """klart files and the other pages go to the desktop over D-Bus; only with none running
        does a new ui.py start. The folder is made absolute: the desktop has its own folder."""
        K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        launch, asked, call = K["main"], [], Mock(return_value=0)
        with patch.dict(launch.__globals__, hand_over=call, ask_desktop=lambda *args: asked.append(args) or True):
            for action in ("files", "settings", "apps", "trash", "keys"):
                self.assertEqual(launch(action), 0)
            launch("files", "Dokument")
            launch("desktop")
            asked_at_once, asked[:] = list(asked), []
            for args in (["files"], ["settings"], ["apps"], ["trash"], ["shortcuts"], ["files", "Dokument"]):
                self.assertTrue(K["at_once"](*K["command"](args)), args)
            self.assertTrue(K["at_once"]("search"))
            with patch.dict("os.environ", {"KLART_RESERV": "1"}):  # The desktop's own Sök could not open.
                self.assertFalse(K["at_once"]("search"))
            self.assertEqual(asked.pop(), ("search",))
            self.assertFalse(K["at_once"]("desktop"))
        self.assertEqual(asked, asked_at_once, "the short way asks for the same as main()")
        self.assertEqual(asked[:5], [("files",), ("settings",), ("apps",), ("trash",), ("keys",)])
        self.assertEqual(asked[5], ("files", str(Path.cwd() / "Dokument")))
        call.assert_called_once_with(["/usr/bin/python3", "-B", "/usr/share/klart/ui.py", "desktop"])
        run = Mock(return_value=0)
        with patch.dict("os.environ", {"XDG_ACTIVATION_TOKEN": "t1"}):
            self.assertTrue(K["ask_desktop"]("files", "/tmp", run=run))
        command = run.call_args[0][0]
        self.assertEqual(command[command.index("Activate"):], ["Activate", "sava{sv}", "open", "1", "as", "2", "files", "/tmp",
                                                               "1", "activation-token", "s", "t1"])
        self.assertFalse(K["ask_desktop"]("files", run=Mock(side_effect=OSError)))
        self.assertFalse(K["ask_desktop"]("files", run=Mock(return_value=1)))
        self.assertEqual([K["quiet"](["sh", "-c", f"echo x; exit {code}"]) for code in (0, 3)], [0, 3])
        with self.assertRaises(OSError):
            K["quiet"](["finns-inte-alls"])
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn('Gio.SimpleAction.new("open", GLib.VariantType.new("as"))', ui)

    def test_notes_and_ai_open_in_the_running_desktop(self):
        """Super + N and Super + A: the desktop opens Anteckningar and AI in its own process, a third
        of the time of a new Python with GTK; their own programs only when no desktop answers."""
        K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        launch, asked, call = K["main"], [], Mock(return_value=0)
        with patch.dict(launch.__globals__, hand_over=call, ask_desktop=lambda *args: asked.append(args) or True):
            self.assertEqual(launch("notes"), 0)
            self.assertEqual(launch("notes", "Allmänt/Välkommen.md"), 0)
            self.assertEqual(launch("ai"), 0)
            self.assertEqual(launch("ai", "?hur låser jag skärmen"), 0)
        call.assert_not_called()
        self.assertEqual(asked, [("notes",), ("notes", str(Path.cwd() / "Allmänt/Välkommen.md")),
                                 ("ai", str(Path.cwd())), ("ai", str(Path.cwd()), "?hur låser jag skärmen")])
        with patch.dict(launch.__globals__, hand_over=call, ask_desktop=lambda *args: False,
                        shelf=lambda *a, **k: None):
            launch("notes")
            launch("ai", "kod")
        self.assertEqual([c.args[0][-2:] for c in call.call_args_list],
                         [["-B", "/usr/share/klart/notesapp.py"], ["/usr/share/klart/aiwindow.py", "kod"]])
        ui = (ROOT / "desktop/ui.py").read_text()
        self.assertIn('elif mode in ("notes", "ai"):', ui)
        for name in ("notesapp.py", "aiwindow.py"):
            source = (ROOT / "desktop" / name).read_text()
            before_main = source.split('if __name__ == "__main__":')[0]
            self.assertNotIn("set_prgname", before_main, f"{name} would rename the desktop when it is loaded there")

    def test_one_argument_reaches_the_action_and_the_rest_opens_search(self):
        command = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))["command"]
        self.assertEqual(command(["settings", "natverk"]), ["settings", "natverk"])
        self.assertEqual(command(["files", "Bilder"]), ["files", "Bilder"])
        self.assertEqual(command(["settings"]), ["settings"])
        self.assertEqual(command([]), ["search"])
        self.assertEqual(command(["terminal", "extra"]), ["search"])

    def test_every_search_entry_for_klart_is_an_action_the_launcher_knows(self):
        launcher = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        source = (ROOT / "live/config/includes.chroot/usr/local/bin/klart").read_text()
        actions = {command[1] for command in launcher["CORE"].values() if command[0] == "klart"}
        self.assertIn("terminal", actions)
        self.assertNotIn("layout", actions)
        for action in actions:
            self.assertTrue(action in launcher["PAGES"] or f'"{action}"' in source[source.index("def main("):]
                            or f'"{action}"' in source[source.index("def at_once("):source.index("# KLART's own entries")], action)
        self.assertTrue(callable(launcher["main"]))

    def test_gtk_settings_follow_klart_and_keep_the_users_own_lines(self):
        from model import gtk_settings, write_gtk_settings
        on = {"app_theme": True, "dark": False}
        self.assertEqual(gtk_settings(on), "[Settings]\ngtk-theme-name=KLART\ngtk-application-prefer-dark-theme=false\n"
                         "gtk-decoration-layout=:minimize,maximize,close\n")
        own = "[Settings]\ngtk-font-name=Inter 11\ngtk-theme-name=Old\n\n[Other]\ngtk-theme-name=keep\n"
        text = gtk_settings({"app_theme": False, "dark": True}, own)
        self.assertIn("gtk-font-name=Inter 11", text)
        self.assertIn("gtk-theme-name=Adwaita\ngtk-application-prefer-dark-theme=true", text)
        self.assertNotIn("gtk-theme-name=Old", text)
        self.assertIn("[Other]\ngtk-theme-name=keep", text)
        self.assertEqual(gtk_settings(on, gtk_settings(on, own)), gtk_settings(on, own))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gtk-3.0/settings.ini"
            write_gtk_settings(on, path)
            self.assertEqual(path.read_text(), gtk_settings(on))
            before = path.stat().st_mtime_ns
            write_gtk_settings(on, path)
            self.assertEqual(path.stat().st_mtime_ns, before)

    def test_seed_never_replaces_the_users_own_config(self):
        from model import seed
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "foot.ini", Path(tmp) / "config/foot/foot.ini"
            source.write_text("font=JetBrains Mono:size=11\n")
            self.assertTrue(seed(source, target))
            self.assertEqual(target.read_text(), source.read_text())
            target.write_text("font=mine\n")
            self.assertFalse(seed(source, target))
            self.assertEqual(target.read_text(), "font=mine\n")
            self.assertFalse(seed(Path(tmp) / "missing", Path(tmp) / "other.ini"))
            self.assertEqual(sorted(p.name for p in target.parent.iterdir()), ["foot.ini"])

    def test_impress_is_searchable_and_themed_like_writer(self):
        launcher = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        self.assertEqual(launcher["CORE"]["Impress  ·  presentation"], ("klart", "impress"))
        packages = (ROOT / "live/config/package-lists/klart.list.chroot").read_text().split()
        self.assertIn("libreoffice-impress", packages)

    def test_shelf_requests_go_over_dbus_and_never_fail_the_launcher(self):
        launcher = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))
        run = Mock()
        launcher["shelf"]("capture", run=run)
        args = run.call_args[0][0]
        self.assertEqual(args[:3], ["busctl", "--user", "--timeout=2"])
        self.assertEqual(args[-4:], ["sava{sv}", "capture", "0", "0"])
        launcher["shelf"]("forget", run=Mock(side_effect=OSError))
        # Sent without waiting: the request comes back to wait for later, or nothing when it fails.
        started = Mock(return_value="request")
        self.assertEqual(launcher["shelf"]("capture", start=started), "request")
        self.assertEqual(started.call_args[0][0][-4:], ["sava{sv}", "capture", "0", "0"])
        self.assertIsNone(launcher["shelf"]("capture", start=Mock(side_effect=OSError)))
        run = Mock()
        with patch.dict(launcher["detached"].__globals__["subprocess"].__dict__, {"run": run}):
            launcher["detached"](["busctl", "x y"])
        self.assertEqual(run.call_args[0][0], ["sh", "-c", '"$@" &', "sh", "busctl", "x y"])
        for gone in ("next", "previous", "rm -rf"):
            with self.assertRaises(ValueError):
                launcher["shelf"](gone, run=run)
        # Alt + Tab and Super + 1–9 call busctl from Labwc directly, not through the launcher.
        self.assertEqual(launcher["main"]("next"), 2)

    def test_package_has_all_dependencies_in_live(self):
        deb = runpy.run_path(str(ROOT / "scripts/desktop-deb"))
        pkgs = (ROOT / "live/config/package-lists/klart.list.chroot").read_text().split()
        self.assertEqual(set(deb["DEPENDS"].split(", ")) - set(pkgs), set())
        # The list in check-iso as bash reads it, with its {braces} written out.
        script = (ROOT / "scripts/check-iso").read_text()
        start = script.index("for path in usr/bin/libreoffice") + len("for path in ")
        looked_for = set(subprocess.run(["bash", "-c", "printf '%s\\n' " + script[start:script.index("; do", start)]],
                                        capture_output=True, text=True, check=True).stdout.splitlines())
        self.assertEqual({"usr/share/klart/" + name for name in deb["ASSETS"]} - looked_for, set())

    def test_shelf_names_keep_privacy_and_work_without_icons(self):
        title = M["shelf_title"]
        self.assertEqual(title("Plan\n  A", 0, True), "Plan A")
        self.assertEqual(title("Hemlig titel", 1, False), "Fönster 2")
        self.assertEqual(title(None, 0, True), "Fönster 1")
        self.assertEqual(title("   ", 2, True), "Fönster 3")

    def test_text_chrome_keeps_window_controls(self):
        import xml.etree.ElementTree as ET
        tree = ET.parse(ROOT / "live/config/includes.chroot/etc/xdg/labwc/rc.xml")
        # KLART LUFT 2.0: Minimera, Maximera and Stäng, monochrome, on the right.
        self.assertEqual(tree.findtext("theme/titlebar/layout"), ":iconify,max,close")
        # Text and pictures of windows, never icons.
        for name in ("ui.py", "widgets.py", "folder.py", "settingspage.py", "explorer.py", "switcher.py"):
            code = (ROOT / "desktop" / name).read_text()
            for source in ("CellRendererPixbuf", "new_from_gicon", "new_from_icon_name", "set_icon_name", "get_icon"):
                self.assertNotIn(source, code, name)

    def test_theme_scope_and_opt_out(self):
        env = M["app_environment"]
        prefs = M["DEFAULTS"].copy()
        for app in ("/usr/bin/geany", "mypaint", "pitivi"):
            self.assertEqual(env(app, prefs), {"GTK_THEME": "KLART"}, app)
        self.assertEqual(env("pencil2d", prefs), {})  # Qt: themed through QT_QPA_PLATFORMTHEME instead.
        self.assertEqual(env("firefox-esr", prefs), {})
        self.assertEqual(env("/usr/bin/obs", prefs), {"QT_QPA_PLATFORMTHEME": "qt6ct"})  # Qt 6.
        self.assertEqual(env("pavucontrol", prefs), {})  # GTK 4: KLART's gtk-4.0/gtk.css instead.
        self.assertEqual(env(None, prefs), {})
        prefs["dark"] = True
        self.assertEqual(env("libreoffice", prefs), {"GTK_THEME": "KLART:office-dark", "SAL_USE_VCLPLUGIN": "gtk3"})
        prefs["app_theme"] = False
        for app in ("libreoffice", "scratch", "geany", "mypaint"):
            self.assertEqual(env(app, prefs), {})

    def test_measure_memory_and_missing_procfs(self):
        read = M["memory_snapshot"]
        path = self.root / "status"
        self.assertEqual(read(path), {})
        path.write_text("Name: python3\nVmRSS: 512 kB\nVmHWM: 2048 kB\n")
        self.assertEqual(read(path), {"VmRSS": 524288, "VmHWM": 2097152})
        for bad in ("VmRSS: 7 TB", "VmRSS: -1 kB", "VmRSS: -"):
            path.write_text(bad)
            self.assertEqual(read(path), {})

    def test_writer_and_calc_launch_without_a_shell(self):
        launch = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))["main"]
        with patch.object(sys, "path", list(sys.path)), patch("subprocess.call", return_value=0) as call, \
                patch.dict(launch.__globals__, program_style=lambda _: None):
            for mode in ("writer", "calc"):
                self.assertEqual(launch(mode), 0)
                call.assert_called_with(["libreoffice", "--" + mode])
            self.assertEqual(launch("writer; exit"), 2)
            self.assertEqual(call.call_count, 2)

    def test_address_keeps_literal_names_and_resolves_home(self):
        target = M["address_target"]
        self.assertEqual(target(self.root, "~/Dokument"), Path.home() / "Dokument")
        self.assertEqual(target(self.root, "/tmp/test"), Path("/tmp/test"))
        self.assertEqual(target(self.root, " fil; $test "), self.root / " fil; $test ")
        for text in ("", "~klart-nonexistent-account-0987654/test"):
            with self.assertRaises(ValueError):
                target(self.root, text)
