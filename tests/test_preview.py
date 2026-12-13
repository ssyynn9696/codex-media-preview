"""CLI tests use only synthetic pixel buffers in a temporary directory."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, PngImagePlugin


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"


class PreviewCLI(unittest.TestCase):
    def setUp(self):
        local = tempfile.TemporaryDirectory()
        self.addCleanup(local.cleanup)
        self.root = Path(local.name)
        self.a = self.root / "样例 A.png"
        self.b = self.root / "image B.png"
        self.out = self.root / "scratch"
        info = PngImagePlugin.PngInfo()
        info.add_text("Comment", "private source metadata")
        self.base = Image.new("RGBA", (640, 360), (80, 40, 11, 120))
        self.base.save(self.a, pnginfo=info)
        self.original = self.a.read_bytes()

    def run_tool(self, *args, tool="preview", failure=False):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / (tool + ".py")), *map(str, args)],
                                capture_output=True, timeout=45)
        self.assertEqual(result.returncode, 2 if failure else 0, result.stderr)
        self.assertEqual(self.a.read_bytes(), self.original)
        if failure:
            self.assertFalse(result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)
            return
        return json.loads(result.stdout)

    def preview(self, *args, **kwargs):
        return self.run_tool(*args, "--out", self.out, **kwargs)

    def test_thumbnail_reuse_and_conflict(self):
        one = self.preview("images", self.a, "--edge", 320)["preview"]
        self.assertEqual(one["size"], [320, 180])
        self.assertFalse(one["reused"])
        dest = Path(one["file"])
        self.assertEqual(dest.stat().st_size, one["bytes"])
        self.assertNotIn(b"private source metadata", dest.read_bytes())
        self.assertTrue(self.preview("images", self.a, "--edge", 320)["preview"]["reused"])
        dest.write_bytes(b"unrelated")
        self.preview("images", self.a, "--edge", 320, failure=True)
        self.assertEqual(dest.read_bytes(), b"unrelated")

    def test_no_upscale_and_dedup(self):
        self.b.write_bytes(self.original)
        obj = self.preview("images", self.a, self.b)
        self.assertEqual(obj["preview"]["size"], [640, 360])
        self.assertEqual(obj["duplicate_of"], {"2": 1})
        self.assertEqual(obj["source_bytes"], 2 * len(self.original))

    def test_multiple_tiles(self):
        Image.new("RGB", (110, 410), "blue").save(self.b)
        r = self.preview("images", self.a, self.b, self.a, "--edge", 512)
        self.assertEqual(r["duplicate_of"], {"3": 1})
        self.assertLessEqual(max(r["preview"]["size"]), 512)

    def test_content_inventory(self):
        self.b.write_bytes(b"tiny")
        data = self.run_tool(self.a, self.a, self.b, "--compare", self.b, tool="measure")
        self.assertEqual(data["inputs"]["duplicate_bytes"], len(self.original))
        self.assertEqual(data["difference_bytes"], 2 * len(self.original))
        self.assertNotIn("image B", str(data))

    def test_validated_crop_no_metadata(self):
        data = self.preview("crop", self.a, "--box", 12, 20, 60, 50)
        with Image.open(data["crops"][0]["file"]) as im:
            self.assertEqual(im.size, (60, 50))
            self.assertEqual(im.getpixel((0, 0)), (80, 40, 11, 120))
            self.assertNotIn("Comment", im.info)
        self.preview("crop", self.a, "--box", 12, 20, 690, 50, failure=True)

    def test_rotation(self):
        exif = Image.Exif()
        exif[274] = 6
        self.base.save(self.b, exif=exif)
        obj = self.preview("crop", self.b, "--box", 1, 2, 200, 500)
        self.assertEqual(obj["source_size"], [360, 640])

    def test_exact_change_detection(self):
        for color in ((81, 40, 11, 120), (80, 40, 11, 121)):
            b = self.base.copy()
            b.putpixel((238, 52), color)
            b.save(self.b)
            delta = self.preview("diff", self.a, self.b, "--pad", 6)
            self.assertEqual(delta["changed_box"], [238, 52, 239, 53])
            self.assertEqual(delta["crop_box"], [232, 46, 245, 59])
            with Image.open(delta["crops"][1]["file"]) as im:
                self.assertEqual(im.getpixel((6, 6)), color)

    def test_same_pixels_different_metadata(self):
        self.base.save(self.b)
        self.assertIsNone(self.preview("diff", self.a, self.b)["changed_box"])
        self.assertFalse(self.out.exists())

    def test_declines_invalid_inputs(self):
        self.b.write_bytes(b"corrupt")
        self.preview("images", self.b, failure=True)
        self.preview("images", "https://example.invalid/image", failure=True)
        self.preview("images", self.a, "--edge", 0, failure=True)
        self.preview("images", *([self.a] * 13), failure=True)
        Image.new("RGB", (50, 50), "white").save(self.b)
        self.preview("diff", self.a, self.b, failure=True)
        Image.new("I;16", (50, 50)).save(self.b)
        self.preview("images", self.b, failure=True)
        self.assertFalse(self.out.exists())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg optional")
    def test_video_cli(self):
        video = self.root / "clip.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=200x100:duration=2:rate=12", "-c:v", "mpeg4", str(video)],
                       check=True, timeout=20)
        result = self.preview("video", video, "--frames", 4)
        self.assertEqual(result["requested_seconds"], [0.25, 0.75, 1.25, 1.75])
        self.assertTrue(Path(result["preview"]["file"]).is_file())


if __name__ == "__main__":
    unittest.main()
