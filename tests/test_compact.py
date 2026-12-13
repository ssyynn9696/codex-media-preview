"""Test full-resolution crops with optional removal of a constant alpha channel."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image, PngImagePlugin

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import preview
sys.path.pop(0)


class CompactTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.a, self.b, self.out = root / "a.png", root / "b.png", root / "scratch"

    def run_cli(self, *args):
        out = io.StringIO()
        with patch.object(sys, "argv", ["preview.py", *map(str, args), "--out", str(self.out)]), redirect_stdout(out):
            self.assertEqual(preview.main(), 0)
        return json.loads(out.getvalue())

    def check(self, report, expected, mode):
        with Image.open(report["file"]) as saved:
            self.assertEqual(saved.format, "PNG")
            self.assertEqual(saved.mode, mode)
            self.assertEqual(report.get("mode", mode), mode)
            self.assertEqual(saved.size, expected.size)
            self.assertEqual(saved.convert("RGBA").tobytes(), expected.convert("RGBA").tobytes())

    def test_opaque_decision_is_per_tile_and_does_not_change_default(self):
        pixels = Image.new("RGBA", (256, 256), (23, 44, 65, 255))
        pixels.putpixel((1, 1), (10, 11, 12, 0))
        pixels.save(self.a)
        args = ["crop", self.a, "--box", 2, 2, 112, 80]
        for flag, mode in [([], "RGBA"), (["--compact"], "RGB")]:
            report = self.run_cli(*args, *flag)
            self.check(report["crops"][0], pixels.crop((2, 2, 114, 82)), mode)

    def test_alpha_change_and_hidden_color_keep_exact_pixels(self):
        for left, right in [((4, 5, 6, 255), (4, 5, 6, 254)), ((7, 2, 5, 0), (8, 2, 5, 0))]:
            images = []
            for value, path in [(left, self.a), (right, self.b)]:
                pixels = Image.new("RGBA", (512, 384), "white")
                pixels.putpixel((110, 121), value)
                pixels.save(path)
                images.append(pixels)
            result = self.run_cli("diff", self.a, self.b, "--compact", "--skip-full-frame")
            self.assertEqual(result["changed_box"], [110, 121, 111, 122])
            item, = result["regions"]
            for index, value in enumerate([left, right]):
                self.check(item["crops"][index], images[index].crop(item["crop_box"]),
                           "RGB" if value[3] == 255 else "RGBA")

    def test_transparency_key_and_display_metadata(self):
        picture = Image.new("RGB", (90, 70), (8, 9, 10))
        picture.putpixel((3, 5), (1, 2, 3))
        metadata = PngImagePlugin.PngInfo()
        metadata.add(b"sRGB", b"\x00")
        picture.save(self.a, transparency=(1, 2, 3), pnginfo=metadata)
        report = self.run_cli("crop", self.a, "--compact", "--box", 0, 0, 12, 12)
        self.assertTrue(report["prefer_originals"])
        with Image.open(self.a) as original:
            self.check(report["crops"][0], original.convert("RGBA").crop((0, 0, 12, 12)), "RGBA")


if __name__ == "__main__":
    unittest.main()
