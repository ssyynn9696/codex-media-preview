"""Synthetic counterexamples to treating a small review copy as the source."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

from PIL import Image, PngImagePlugin, features

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import lossless
import preview
sys.path.pop(0)


def chunk(kind, value):
    return (struct.pack(">I", len(value)) + kind + value
            + struct.pack(">I", zlib.crc32(kind + value)))


class VisualIntegrity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.a, self.b, self.out = root / "a.png", root / "b.png", root / "scratch"
        self.image = Image.new("RGB", (120, 100), "gray")
        self.image.save(self.a, compress_level=0)

    def run_preview(self, *args, error=None):
        stdout, stderr = io.StringIO(), io.StringIO()
        argv = ["preview.py", *map(str, args), "--out", str(self.out)]
        with patch.object(sys, "argv", argv), redirect_stdout(stdout), redirect_stderr(stderr):
            status = preview.main()
        if error:
            self.assertEqual(status, 2)
            self.assertIn(error, stderr.getvalue())
            self.assertFalse(stdout.getvalue())
            return
        self.assertEqual(status, 0, stderr.getvalue())
        return json.loads(stdout.getvalue())

    def test_same_pixels_different_display_metadata(self):
        base = self.a.read_bytes()
        for kind, value in (
            (b"gAMA", struct.pack(">I", 45455)), (b"sRGB", b"\x00"),
            (b"iCCP", b"test\0\0" + zlib.compress(b"synthetic profile")),
            (b"cICP", bytes([1, 13, 0, 1])), (b"pHYs", struct.pack(">IIB", 300, 150, 1)),
        ):
            with self.subTest(kind=kind):
                self.b.write_bytes(base[:33] + chunk(kind, value) + base[33:])
                report = self.run_preview("diff", self.a, self.b, "--regions")
                self.assertIsNone(report["changed_box"])
                self.assertEqual(report["strategy"], "inspect_originals")
                self.assertTrue(report["prefer_originals"])
                self.assertIn("metadata", report["review_reasons"][0])
                self.assertTrue(lossless.make_copy(self.b, self.out)["use_original"])
        self.assertFalse(self.out.exists())

    def test_xmp_orientation_in_png_text(self):
        for method, compressed in (("add_text", False), ("add_text", True), ("add_itxt", False)):
            text = PngImagePlugin.PngInfo()
            getattr(text, method)("XML:com.adobe.xmp", '<data tiff:Orientation="6" />', zip=compressed)
            self.image.save(self.b, pnginfo=text, compress_level=0)
            self.assertFalse(lossless.plain_png(self.b))
            self.assertTrue(lossless.make_copy(self.b, self.out)["use_original"])
            report = self.run_preview("crop", self.b, "--box", 0, 0, 10, 10)
            self.assertTrue(report["prefer_originals"])
            self.assertLess(report["review_bytes"], report["source_bytes"])

    def test_jpeg_profile_risk_in_overview_and_changed_pair(self):
        private = b"synthetic private marker"
        self.image.save(self.b, format="JPEG", icc_profile=private)
        overview = self.run_preview("images", self.b)
        self.assertTrue(overview["lossy"])
        self.assertTrue(overview["prefer_originals"])
        self.image.putpixel((0, 0), (10, 30, 40))
        self.image.save(self.a, compress_level=0)
        pair = self.run_preview("diff", self.a, self.b, "--pad", 0)
        self.assertTrue(pair["prefer_originals"])
        self.assertIsNotNone(pair["changed_box"])
        for item in [overview["preview"], *pair["crops"]]:
            self.assertNotIn(private, Path(item["file"]).read_bytes())

    def test_low_bit_grayscale_transparency_and_high_bit_rgb(self):
        # A gray sample of 1 expands to 85 or 17 in 8-bit pixels. Some decoders
        # still compare it to the unexpanded transparency key of 1.
        for depth, color, extra, data, error in (
            (2, 0, chunk(b"tRNS", b"\0\1"), b"\x40", "grayscale transparency"),
            (4, 0, chunk(b"tRNS", b"\0\1"), b"\x10", "grayscale transparency"),
            (16, 2, b"", b"\0\1" * 3, "High bit-depth"),
        ):
            header = struct.pack(">IIBBBBB", 1, 1, depth, color, 0, 0, 0)
            prefix = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            suffix = chunk(b"IDAT", zlib.compress(b"\0" + data)) + chunk(b"IEND", b"")
            self.a.write_bytes(prefix + suffix)
            self.b.write_bytes(prefix + extra + suffix)
            self.run_preview("diff", self.a, self.b, error=error)
        self.assertFalse(self.out.exists())

    def test_incomplete_png_is_not_accepted_despite_decodable_pixels(self):
        self.b.write_bytes(self.a.read_bytes()[:-4])
        self.run_preview("diff", self.a, self.b, error="PNG layout")
        self.assertTrue(lossless.make_copy(self.b, self.out)["use_original"])
        self.assertFalse(self.out.exists())

    def test_invalid_image_data_checksum_is_not_an_equal_image(self):
        data = bytearray(self.a.read_bytes())
        start = data.index(b"IDAT")
        size = int.from_bytes(data[start-4:start], "big")
        data[start+4+size] ^= 1
        self.b.write_bytes(data)
        self.run_preview("diff", self.a, self.b, "--regions", error="PNG layout")
        self.assertTrue(lossless.make_copy(self.b, self.out)["use_original"])
        self.assertFalse(self.out.exists())

    def test_equal_jpegs_can_hide_a_real_rgba_change(self):
        pixels = Image.new("RGBA", (32, 32), (80, 120, 90, 0))
        pixels.save(self.a)
        pixels.putpixel((8, 13), (81, 120, 90, 0))
        pixels.save(self.b)
        left, right = (self.run_preview("images", path) for path in (self.a, self.b))
        self.assertEqual(left["preview"]["file"], right["preview"]["file"])
        self.assertTrue(left["lossy"])
        report = self.run_preview("diff", self.a, self.b, "--pad", 0)
        self.assertEqual(report["changed_box"], [8, 13, 9, 14])
        with Image.open(report["crops"][1]["file"]) as crop:
            self.assertEqual(crop.getpixel((0, 0)), (81, 120, 90, 0))

    def test_no_size_gain_in_all_image_modes(self):
        for path, color in ((self.a, "red"), (self.b, "blue")):
            Image.new("RGBA", (8, 8), color).save(path)
        for args in (("crop", self.a, "--box", 0, 0, 8, 8), ("diff", self.a, self.b),
                     ("diff", self.a, self.b, "--regions"), ("images", *([self.a] * 8))):
            with self.subTest(args=args):
                report = self.run_preview(*args)
                self.assertTrue(report["prefer_originals"])
                if args[0] == "images":
                    self.assertLess(report["review_bytes"], report["source_bytes"])
                    self.assertEqual(report["unique_source_bytes"], self.a.stat().st_size)
                    self.assertGreaterEqual(report["review_bytes"], report["unique_source_bytes"])
                else:
                    self.assertEqual(report["review_bytes"], report["source_bytes"])

    def test_full_frame_skip_preserves_distant_changes_and_skips_dense_encoding(self):
        self.image.putpixel((0, 0), (10, 0, 0))
        self.image.putpixel((119, 99), (10, 0, 0))
        self.image.save(self.b)
        report = self.run_preview("diff", self.a, self.b, "--pad", 1, "--skip-full-frame")
        self.assertEqual(report["strategy"], "regions")
        self.assertEqual(len(report["regions"]), 2)
        Image.new("RGB", self.image.size, "red").save(self.b)
        with patch.object(preview, "save_review", side_effect=AssertionError):
            report = self.run_preview("diff", self.a, self.b, "--skip-full-frame")
        self.assertEqual(report["strategy"], "inspect_originals")
        self.assertTrue(report["prefer_originals"])
        self.assertEqual(report["review_bytes"], 0)
        self.assertEqual(report["changed_box"], [0, 0, 120, 100])

    def test_recheck_unchanged_pixels_and_even_skipped_duplicates(self):
        read = preview.read_image

        def change_input(path):
            result = read(path)
            self.b.write_bytes(b"replaced during review")
            return result

        for args in (("diff", self.b, self.a), ("images", self.a, self.b)):
            self.b.write_bytes(self.a.read_bytes())
            with patch.object(preview, "read_image", side_effect=change_input):
                self.run_preview(*args, error="changed during review")

    @unittest.skipUnless(features.check("webp"), "optional WebP support")
    def test_lossless_rechecks_input_before_accepting_copy(self):
        save = Image.Image.save

        def change_input(image, *args, **kwargs):
            save(image, *args, **kwargs)
            self.a.write_bytes(b"replaced during review")

        with patch.object(Image.Image, "save", change_input):
            report = lossless.make_copy(self.a, self.out)
        self.assertTrue(report["use_original"])
        self.assertIn("changed during review", report["reason"])
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
