"""Check fidelity and conservative fallbacks against synthetic local fixtures."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, PngImagePlugin, features

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import lossless
import measure
sys.path.pop(0)


class LocalChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.image = self.root / "图 A.png"
        self.out = self.root / "review"

    def test_skip_hashes_for_different_sizes(self):
        paths = [self.root / str(i) for i in (1, 2, 3, 4)]
        for path, data in zip(paths, [b"a", b"xx", b"ab", b"abc"]):
            path.write_bytes(data)
        with patch.object(measure, "file_hash", wraps=measure.file_hash) as digest:
            result = measure.inventory([str(p) for p in paths])
            self.assertEqual(result["unique_bytes"], 8)
            self.assertEqual(digest.call_count, 2)
        with patch.object(measure, "file_hash", side_effect=AssertionError):
            self.assertEqual(measure.inventory([str(paths[0])])["unique_bytes"], 1)

    def test_excerpts_disclose_omitted_matches(self):
        log = self.root / "log"
        log.write_bytes(b"warning detail\n" * 2000)
        out = subprocess.check_output([sys.executable, "-B", str(SCRIPTS / "excerpt.py"),
                                       str(log), "--match", "warn", "--max-bytes", "256"])
        self.assertLessEqual(len(out), 256)
        header = dict(field.split("=") for field in out.decode().splitlines()[0][1:-1].split())
        self.assertGreater(int(header["omitted_hits"]), 0)
        self.assertEqual(int(header["omitted_hits"]) + int(header["shown"]), 2000)

    @unittest.skipUnless(features.check("webp"), "optional WebP support")
    def test_all_pixels_verified_and_source_unchanged(self):
        pix = Image.new("RGBA", (1000, 500), (12, 30, 20, 255))
        pix.putpixel((987, 411), (6, 66, 9, 0))
        pix.putpixel((5, 50), (21, 21, 21, 81))
        text = PngImagePlugin.PngInfo()
        text.add_text("Comment", "Private synthetic comment")
        pix.save(self.image, pnginfo=text, compress_level=0)
        original = self.image.read_bytes()
        result = lossless.make_copy(self.image, self.out)
        if result["use_original"]:
            # Older WebP encoders may zero hidden RGB. Such copies must never be used.
            self.assertEqual(result["reason"], "Decoded pixels differ.")
            pix.putpixel((987, 411), (6, 66, 9, 1))
            pix.save(self.image, pnginfo=text, compress_level=0)
            original = self.image.read_bytes()
            result = lossless.make_copy(self.image, self.out)
        self.assertFalse(result["use_original"])
        dest = Path(result["file"])
        self.assertLess(dest.stat().st_size, len(original))
        with Image.open(dest) as copy:
            self.assertEqual(copy.size, pix.size)
            self.assertEqual(copy.convert("RGBA").tobytes(), pix.tobytes())
        self.assertEqual(self.image.read_bytes(), original)
        self.assertNotIn(b"Private synthetic comment", dest.read_bytes())
        self.assertEqual(lossless.make_copy(self.image, self.out)["file"], str(dest))
        dest.write_bytes(b"other data")
        self.assertTrue(lossless.make_copy(self.image, self.out)["use_original"])
        self.assertEqual(dest.read_bytes(), b"other data")

    def test_metadata_and_small_images_fall_back(self):
        pix = Image.new("RGB", (400, 300), "red")
        pix.save(self.image)
        self.assertTrue(lossless.make_copy(self.image, self.out)["use_original"])
        for meta in ("sRGB", "gAMA", "cICP", "iCCP", "eXIf", "acTL"):
            # Exercise filtering before any image decode.
            mock_header = self.image.read_bytes()[:33]
            self.image.write_bytes(mock_header + b"\0\0\0\1" + meta.encode() + b"\x01" + bytes(45000))
            self.assertFalse(lossless.plain_png(self.image))
            self.assertTrue(lossless.make_copy(self.image, self.out)["use_original"])
        self.assertFalse(self.out.exists())

    def test_reject_changed_pixel_and_poor_compression(self):
        pix = Image.new("RGBA", (200, 125), (20, 50, 10, 255))
        pix.save(self.image, compress_level=0)
        def substitute(_, buffer, **kwargs):
            buffer.write(wrong.getvalue())
        wrong = io.BytesIO()
        with patch.object(lossless.features, "check", return_value=True), patch.object(Image.Image, "save", substitute):
            wrong.write(bytes(100000))
            self.assertTrue(lossless.make_copy(self.image, self.out)["use_original"])
        if features.check("webp"):
            wrong = io.BytesIO()
            pix.putpixel((99, 50), (21, 50, 10, 255))
            pix.save(wrong, format="WEBP", lossless=True)
            with patch.object(Image.Image, "save", substitute):
                self.assertEqual(lossless.make_copy(self.image, self.out)["reason"], "Decoded pixels differ.")
        self.assertFalse(self.out.exists())

    def test_invalid_image_and_remote_path(self):
        for name in ("https://invalid.example/foo.png", "missing.png"):
            output = subprocess.check_output([sys.executable, "-B", str(SCRIPTS / "lossless.py"),
                                              name, "--out", str(self.out)])
            self.assertTrue(json.loads(output)["use_original"])
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
