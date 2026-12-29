from pathlib import Path
from unittest import TestCase
import runpy

SMOKE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/smoke"))


class SmokeTest(TestCase):
    def test_pixel_ratio(self):
        image = b"P6\n2 1\n255\n" + bytes([255]*3) + bytes(3)
        sample = SMOKE["fingerprint"](image)
        self.assertEqual(SMOKE["difference"](sample, bytes(6)), .5)
        self.assertEqual(SMOKE["difference"](sample, sample), 0)
        self.assertEqual(SMOKE["difference"](sample, bytes(3)), 1.0)

    def test_alt_tab_back_is_seen_where_the_terminal_covered_the_explorer(self):
        shown = SMOKE["shown_again"]
        desktop = bytes([40] * 4000)                       # The wallpaper.
        explorer = bytes([40] * 2000 + [230, 120] * 1000)  # Light explorer with some content.
        covered = bytes([250] * 3000 + list(explorer[3000:]))  # Light terminal over half of it.
        back = explorer                                 # Alt + Tab: the explorer on top again.
        self.assertEqual(shown(desktop, explorer, covered, back), 1.0)
        self.assertEqual(shown(desktop, explorer, covered, covered), 0.0)  # Alt + Tab did nothing.
        self.assertEqual(shown(desktop, explorer, explorer, back), 0.0)   # Nothing covered it.
        self.assertEqual(shown(desktop, explorer, covered, bytes(3)), 0.0)  # A broken frame.

    def test_partial_frame(self):
        with self.assertRaises(ValueError):
            SMOKE["fingerprint"](b"P6\n2 1\n255\n" + bytes(5))

    def test_offline_firmware(self):
        for mode in ("bios", "uefi"):
            args = SMOKE["arguments"]("test.iso", mode, "test.sock")
            self.assertEqual(args[args.index("-nic")+1], "none")
            self.assertNotIn("qcow2", str(args))
            self.assertEqual(args[args.index("-vga")+1], "std")
            self.assertEqual("OVMF" in str(args), mode == "uefi")

    def test_qmp_events(self):
        from unittest.mock import Mock
        stream = Mock()
        stream.readline.side_effect = [b'{"event":"RESET"}', b'{"return":42}']
        self.assertEqual(SMOKE["qmp"](stream, "query-status"), 42)
        stream.readline.side_effect = [b'{"error":"unknown"}']
        with self.assertRaises(RuntimeError):
            SMOKE["qmp"](stream, "invalid")

    def test_workspace_key_sequence(self):
        from unittest.mock import patch
        import tempfile
        probe = SMOKE["probe"]
        sent = []
        dark, light = bytes(12), bytes([180]*12)
        def fake(channel, action, **args):
            if action == "human-monitor-command":
                sent.append(args["command-line"])
        frames = [dark, dark, light, dark, light, dark, light, light, dark, light]
        with tempfile.TemporaryDirectory() as work, patch.dict(probe.__globals__, qmp=fake,
                print_preview=lambda *_: None, fingerprint=lambda _: frames.pop(0)), \
                patch("time.sleep"), patch.object(Path, "read_bytes", return_value=b""):
            probe(None, Path(work), 10, True)
        self.assertEqual(sent[-3:], ["sendkey meta_l-e", "sendkey meta_l-t", "sendkey alt-tab"])
        self.assertFalse(frames)

    def test_installed_session_skips_live_menu_and_intermediate_previews(self):
        from unittest.mock import patch
        import tempfile
        probe = SMOKE["probe"]
        sent = []
        dark, light = bytes(12), bytes([180]*12)
        def fake(channel, action, **args):
            if action == "human-monitor-command":
                sent.append(args["command-line"])
        frames = [dark, light, dark, light, dark, light, light, dark, light]
        with tempfile.TemporaryDirectory() as work, patch.dict(probe.__globals__, qmp=fake,
                print_preview=lambda *_: self.fail("unexpected preview"),
                fingerprint=lambda _: frames.pop(0)), patch("time.sleep"), \
                patch.object(Path, "read_bytes", return_value=b""):
            probe(None, Path(work), 10, True, live=False)
        self.assertEqual(sent[:2], ["sendkey esc", "sendkey meta_l-t"])  # Esc: the first start's sheet.
        self.assertNotIn("sendkey ret", sent)
        self.assertFalse(frames)

    def test_a_late_terminal_is_waited_for_not_stacked(self):
        """iso-300: a terminal that took longer than 6 s was never seen, since each new Super + T
        stacked another on it. Now the probe waits against the same desktop, and Alt + F4 closes
        until the desktop is back."""
        from unittest.mock import patch
        import tempfile
        probe = SMOKE["probe"]
        sent = []
        dark, light = bytes(12), bytes([180]*12)
        def fake(channel, action, **args):
            if action == "human-monitor-command":
                sent.append(args["command-line"])
        # Desktop; the terminal shows on the third look; one Alt + F4 leaves an earlier terminal,
        # the second brings the desktop back; then search opens and closes.
        frames = [dark, dark, dark, light, light, dark, light, dark]
        with tempfile.TemporaryDirectory() as work, patch.dict(probe.__globals__, qmp=fake,
                print_preview=lambda *_: None, fingerprint=lambda _: frames.pop(0)), \
                patch("time.sleep"), patch.object(Path, "read_bytes", return_value=b""):
            probe(None, Path(work), 10, False, live=False)
        self.assertEqual(sent, ["sendkey esc", "sendkey meta_l-t", "sendkey alt-f4", "sendkey alt-f4",
                                "sendkey meta_l-spc", "sendkey esc"])
        self.assertFalse(frames)

    def test_slow_launch_waits_for_search_before_escape(self):
        from unittest.mock import patch
        import tempfile
        probe = SMOKE["probe"]
        sent = []
        dark, light = bytes(12), bytes([180]*12)
        frames = [dark, light, dark, dark, dark, light, light, dark]

        def fake(channel, action, **args):
            if action == "human-monitor-command":
                if args["command-line"] == "sendkey esc" and sent:  # Not the first start's Esc.
                    self.assertEqual(len(frames), 2)
                sent.append(args["command-line"])

        with tempfile.TemporaryDirectory() as work, patch.dict(probe.__globals__, qmp=fake,
                fingerprint=lambda _: frames.pop(0)), patch("time.sleep"), \
                patch.object(Path, "read_bytes", return_value=b""):
            probe(None, Path(work), 10, live=False)
        self.assertEqual(sent, ["sendkey esc", "sendkey meta_l-t", "sendkey alt-f4", "sendkey meta_l-spc", "sendkey esc"])
        self.assertFalse(frames)

    def test_missing_search_fails_without_sending_blind_escape(self):
        from unittest.mock import patch
        import tempfile
        probe = SMOKE["probe"]
        sent = []
        dark, light = bytes(12), bytes([180]*12)
        frames = [dark, light, dark]

        def fake(channel, action, **args):
            if action == "human-monitor-command":
                sent.append(args["command-line"])

        with tempfile.TemporaryDirectory() as work, patch.dict(probe.__globals__, qmp=fake,
                fingerprint=lambda _: frames.pop(0) if frames else dark), patch("time.sleep"), \
                patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaisesRegex(TimeoutError, "search"):
                probe(None, Path(work), 10, live=False)
        self.assertEqual(sent[0], "sendkey esc")  # The first start's sheet, before anything.
        self.assertNotIn("sendkey esc", sent[1:])

    def test_slow_focus_mode_roundtrip_sends_each_shortcut_once(self):
        from unittest.mock import patch
        import tempfile
        probe = SMOKE["probe"]
        sent = []
        dark, light = bytes(12), bytes([180]*12)
        frames = [dark, light, dark, light, dark, light, light, light, dark, dark, light]

        def fake(channel, action, **args):
            if action == "human-monitor-command":
                if args["command-line"] in ("sendkey meta_l-t", "sendkey alt-tab"):
                    sent.append(len(frames))

        with tempfile.TemporaryDirectory() as work, patch.dict(probe.__globals__, qmp=fake,
                fingerprint=lambda _: frames.pop(0)), patch("time.sleep"), \
                patch.object(Path, "read_bytes", return_value=b""):
            probe(None, Path(work), 10, workspace=True, live=False)
        self.assertEqual(sent, [10, 4, 2])  # Terminal, then terminal over the explorer, then Alt+Tab.
        self.assertFalse(frames)

    def test_guest_keyboard_requires_different_folders_and_correct_restore(self):
        from unittest.mock import patch
        import tempfile
        probe = SMOKE["keyboard_probe"]
        sent = []
        def fake(channel, action, **args):
            if action == "human-monitor-command":
                sent.append(args["command-line"])
        one, two = bytes(240), bytes([180]*240)
        for expected, frames in [(True, [one,two,one,two]), (False,[one]*4), (False,[one,two,one,one])]:
            with tempfile.TemporaryDirectory() as work, patch.dict(probe.__globals__, qmp=fake,
                    print_preview=lambda *_: None, listing_pixels=lambda _: frames.pop(0)), \
                    patch("time.sleep"), patch.object(Path, "read_bytes", return_value=b""):
                if expected:
                    probe(None,Path(work))
                else:
                    with self.assertRaises(AssertionError):
                        probe(None,Path(work))
                start = len(sent) - 1 - sent[::-1].index("sendkey ctrl-l")
                self.assertEqual(sent[start:start + 6], ["sendkey ctrl-l","sendkey dot","sendkey dot",
                                             "sendkey ret","sendkey ctrl-tab","sendkey ctrl-shift-tab"])
                # A failure shows the desktop's log on VT2, typed in letters only.
                self.assertEqual("sendkey ctrl-alt-f2" in sent[start:], not expected)
                sent.clear()

    def test_file_list_diff_ignores_tab_and_focus_but_detects_missing_rows(self):
        region = SMOKE["listing_pixels"]
        header = b"P6\n100 100\n255\n"
        demo = bytearray([255] * 30000)
        empty = region(header + demo)
        demo[:11*300] = bytes(11*300)  # Tab labels and the address bar.
        self.assertEqual(region(header + demo),empty)
        demo[16*300:20*300] = bytes(4*300)  # The grid's first row of folders.
        self.assertGreater(SMOKE["difference"](empty,region(header + demo)), .005)
