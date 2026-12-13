"""Batch review must preserve single-source safeguards and each input's position."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, PngImagePlugin, features

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import lossless
import measure
sys.path.pop(0)


class BatchLossless(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.a, self.b, self.c, self.out = (root / n for n in ("a.png", "图 B.png", "c.png", "copies"))
        self.image = Image.new("RGBA", (144, 100), (50, 60, 70, 255))
        self.image.putpixel((34, 15), (4, 3, 2, 18))
        self.image.save(self.a, compress_level=0)
        self.b.write_bytes(self.a.read_bytes())

    def review(self, *paths):
        stdout = io.StringIO()
        argv = ["lossless.py", *map(str, paths), "--out", str(self.out)]
        with patch.object(sys, "argv", argv), redirect_stdout(stdout):
            lossless.main()
        return json.loads(stdout.getvalue())

    @unittest.skipUnless(features.check("webp"), "optional WebP support")
    def test_single_and_batch_identical_copies_in_order(self):
        self.image.putpixel((34, 15), (3, 3, 2, 18))
        self.image.save(self.c, compress_level=0)
        paths = [self.a, self.c, self.b, self.b, self.a]
        original = [p.read_bytes() for p in paths]
        self.assertEqual(len(original[0]), len(original[1]))
        single = self.review(self.a)
        self.assertNotIn("items", single)
        self.assertFalse(single["use_original"])
        with patch.object(lossless, "make_copy", wraps=lossless.make_copy) as copy:
            items = self.review(*paths)["items"]
        self.assertEqual(copy.call_count, 2)
        self.assertEqual(items[0], dict(single, index=1))
        self.assertEqual([item.get("duplicate_of") for item in items], [None, None, 1, 1, 1])
        for i, (path, item) in enumerate(zip(paths, items, strict=True), 1):
            self.assertEqual(item["index"], i)
            with Image.open(path) as source, Image.open(item["file"]) as review:
                self.assertEqual(review.convert("RGBA").tobytes(), source.convert("RGBA").tobytes())
        self.assertEqual([p.read_bytes() for p in paths], original)
        self.assertEqual(len(list(self.out.iterdir())), 2)

    @unittest.skipUnless(features.check("webp"), "optional WebP support")
    def test_matching_outputs_do_not_merge_distinct_sources(self):
        for path, comment in ((self.a, "first"), (self.b, "other")):
            info = PngImagePlugin.PngInfo()
            info.add_text("Comment", comment)
            self.image.save(path, compress_level=0, pnginfo=info)
        self.assertNotEqual(self.a.read_bytes(), self.b.read_bytes())
        items = self.review(self.a, self.b, self.b)["items"]
        self.assertEqual(items[0]["file"], items[1]["file"])
        self.assertEqual([i.get("duplicate_of") for i in items], [None, None, 2])
        conflict = Path(items[0]["file"])
        conflict.write_bytes(b"unrelated")
        for item in self.review(self.a, self.b, self.b)["items"]:
            self.assertTrue(item["use_original"])
            self.assertNotIn("file", item)
        self.assertEqual(conflict.read_bytes(), b"unrelated")

    def test_fallbacks_do_not_hide_other_items(self):
        info = PngImagePlugin.PngInfo()
        info.add(b"sRGB", b"\0")
        self.image.save(self.c, compress_level=0, pnginfo=info)
        self.b.write_bytes(self.c.read_bytes())
        items = self.review("https://invalid.example/image.png", self.c, self.a, self.b)["items"]
        self.assertEqual([item["index"] for item in items], [1, 2, 3, 4])
        for i in (0, 1, 3):
            self.assertTrue(items[i]["use_original"])
            self.assertIn("reason", items[i])
            self.assertNotIn("file", items[i])
        self.assertEqual(items[3]["duplicate_of"], 2)
        self.assertNotIn("duplicate_of", items[2])
        if features.check("webp"):
            self.assertFalse(items[2]["use_original"])

    def test_hash_only_distinct_same_size_candidates(self):
        Image.new("RGB", (160, 120)).save(self.c, compress_level=0)
        with patch.object(measure, "file_hash", side_effect=AssertionError):
            items = self.review(self.a, self.c, self.a)["items"]
            self.assertEqual(items[2]["duplicate_of"], 1)
        with patch.object(measure, "file_hash", wraps=measure.file_hash) as digest:
            self.review(self.a, self.c, self.b, self.b)
            self.assertEqual(digest.call_count, 2)
        with patch.object(lossless, "MAX_BYTES", 40000), patch.object(measure, "file_hash", side_effect=AssertionError):
            self.assertTrue(all(i["use_original"] for i in self.review(self.a, self.b)["items"]))

    def test_batch_rechecks_even_skipped_duplicates_and_earlier_inputs(self):
        copy = lossless.make_copy
        for changed in (self.a, self.b):
            with self.subTest(changed=changed):
                self.image.save(self.a, compress_level=0)
                self.b.write_bytes(self.a.read_bytes())

                def race(path, out):
                    result = copy(path, out)
                    changed.write_bytes(b"updated after processing")
                    return result

                with patch.object(lossless, "make_copy", side_effect=race):
                    report = self.review(self.a, self.b)
                self.assertTrue(report["use_original"])
                self.assertIn("changed", report["reason"])
                self.assertEqual([item["index"] for item in report["items"]], [1, 2])
                for item in report["items"]:
                    self.assertTrue(item["use_original"])
                    self.assertNotIn("duplicate_of", item)
                    self.assertNotIn("file", item)

    def test_batch_limits(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            self.review(*([self.a] * 13))
        self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.out.exists())
        self.assertEqual(len(self.review(*([self.a] * 12))["items"]), 12)

    def test_late_invalid_transparency_does_not_abort_batch(self):
        import zlib
        data = self.a.read_bytes()
        invalid = bytes(4) + b"tRNS" + zlib.crc32(b"tRNS").to_bytes(4, "big")
        self.b.write_bytes(data[:-12] + invalid + data[-12:])
        items = self.review(self.a, self.b)["items"]
        self.assertTrue(items[1]["use_original"])
        if features.check("webp"):
            self.assertFalse(items[0]["use_original"])

    def test_unavailable_hash_does_not_prevent_independent_review(self):
        with patch.object(lossless, "duplicate_map", side_effect=PermissionError):
            items = self.review(self.a, self.b)["items"]
        self.assertNotIn("duplicate_of", items[1])
        if features.check("webp"):
            self.assertFalse(items[0]["use_original"])
            self.assertFalse(items[1]["use_original"])


if __name__ == "__main__":
    unittest.main()
