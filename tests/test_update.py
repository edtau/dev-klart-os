from pathlib import Path
import tempfile
import runpy
from unittest import TestCase
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
UP = runpy.run_path(str(ROOT / "packaging/klart-update"))
HW = runpy.run_path(str(ROOT / "packaging/klart-hardware"))


class Updates(TestCase):
    def test_limit_key_and_validity(self):
        for url in ("file:///tmp/test", "https://example.org/stable/"):
            source = UP["source_text"](url, "A"*40)
            self.assertIn("Signed-By: /etc/apt/keyrings/klart.gpg " + "A"*40, source)
            self.assertIn("Check-Valid-Until: yes", source)
            self.assertNotIn("Trusted: yes", source)

    def test_reject_unsafe_configuration(self):
        for url in ("http://example.org", "file://server/path", "https://x/\nTrusted: yes", "bad"):
            with self.assertRaises(ValueError):
                UP["source_text"](url, "A"*40)
        with self.assertRaises(ValueError):
            UP["source_text"]("https://example.org", "ABC")

    def test_paused_or_missing_source_does_no_work(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            cmd = Mock()
            with patch.dict(UP["apply"].__globals__, PAUSED=folder/"paused", SOURCE=folder/"no", run=cmd):
                with self.assertRaises(ValueError):
                    UP["apply"]()
                (folder/"paused").touch()
                with self.assertRaises(ValueError):
                    UP["apply"]()
                cmd.assert_not_called()

    def test_read_only_hardware_summary(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            self.assertEqual(HW["report"](root)["Anslutna skärmar"], 0)
            for name in ("net/lo","net/private-name","drm/card0","drm/card0-DP-1","bluetooth/hci0"):
                (root/"class"/name).mkdir(parents=True)
            (root/"class/drm/card0-DP-1/status").write_text("connected\n")
            data = HW["report"](root)
            self.assertEqual(data["Anslutna skärmar"], 1)
            self.assertEqual(data["Nätverksgränssnitt utom loopback"], 1)
            self.assertEqual(data["Bluetooth-styrenheter"], 1)
            self.assertNotIn("private-name", str(data))
