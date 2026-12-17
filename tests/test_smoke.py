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
