"""scripts/check-photos: the screenshot tour's photos at 1280 × 720, in light and in dark."""
import runpy
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:
    from PIL import Image
except ImportError:  # CI's unit test step has Pillow; a bare machine may not.
    Image = None


@unittest.skipIf(Image is None, "Pillow is not installed")
class Photos(unittest.TestCase):
    def setUp(self):
        self.check = runpy.run_path(str(ROOT / "scripts/check-photos"))

    def make(self, folder, size=(1280, 720)):
        for light, dark in self.check["PAIRS"]:
            Image.new("RGB", size, "#f6f8f8").save(folder / f"{light}.png")
            Image.new("RGB", size, "#1c2226").save(folder / f"{dark}.png")
        for name in self.check["MUST"]:
            Image.new("RGB", size, "#f6f8f8").save(folder / f"{name}.png")

    def test_every_view_at_1280_by_720_in_light_and_dark(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.make(folder)
            self.assertEqual(self.check["problems"](folder), [])
            Image.new("RGB", (1280, 720), "#ffffff").save(folder / "51-spel-morkt.png")
            self.assertIn("51-spel-morkt är inte mörkare än 50-spel", self.check["problems"](folder))
            (folder / "24-installningar-ai.png").unlink()
            self.assertIn("24-installningar-ai saknas", self.check["problems"](folder))
        with tempfile.TemporaryDirectory() as tmp:
            self.make(Path(tmp), (1024, 768))
            self.assertTrue(any("(1024, 768)" in line for line in self.check["problems"](Path(tmp))))
        workflow = (ROOT / ".github/workflows/screenshots.yml").read_text()
        self.assertIn("python3 scripts/check-photos evidence", workflow)


if __name__ == "__main__":
    unittest.main()
