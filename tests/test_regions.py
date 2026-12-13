"""CLI coverage for native-size, lossless before/after regions."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image


SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts" / "preview.py"


class RegionTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.out = self.root / "review"
        self.before = Image.new("RGBA", (1024, 640), (20, 40, 80, 0))
        self.after = self.before.copy()

    def compare(self, *options, split=True, rotated=False):
        paths = (self.root / "图 A.png", self.root / "图 B.png")
        originals = (self.before, self.after)
        for source, path in zip(originals, paths):
            if rotated:
                exif = Image.Exif()
                exif[274] = 6
                source.transpose(Image.Transpose.ROTATE_90).save(path, exif=exif)
            else:
                source.save(path)
        args = [sys.executable, "-B", SCRIPT, "diff", *paths, "--out", self.out, *options]
        if split:
            args.append("--regions")
        result = subprocess.run(args, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["source_size"], list(self.before.size))
        if not split:
            return report

        # Restore the entire second image using only the returned patches.
        # Byte equality checks all four channels, even at zero opacity.
        restored = self.before.copy()
        regions = report["regions"]
        self.assertLessEqual(len(regions), 6)
        for region in regions:
            box = tuple(region["crop_box"])
            self.assertEqual(len(region["crops"]), 2)
            for item, source in zip(region["crops"], originals):
                with Image.open(item["file"]) as crop:
                    self.assertEqual(crop.format, "PNG")
                    self.assertEqual(crop.mode, "RGBA")
                    expected = source.crop(box)
                    self.assertEqual(crop.size, expected.size)
                    self.assertTrue(crop.tobytes() == expected.tobytes())
                    if source is self.after:
                        restored.paste(crop, box)
        self.assertTrue(restored.tobytes() == self.after.tobytes())
        return report

    def test_four_channels_at_edges_and_default_padding(self):
        # Include otherwise invisible RGB changes behind a transparent pixel.
        self.after.putpixel((0, 0), (21, 40, 80, 0))
        self.after.putpixel((1023, 0), (20, 41, 80, 0))
        self.after.putpixel((0, 639), (20, 40, 81, 0))
        self.after.putpixel((1023, 639), (20, 40, 80, 1))
        report = self.compare()
        self.assertEqual(report["strategy"], "regions")
        self.assertEqual(report["changed_box"], [0, 0, 1024, 640])
        self.assertEqual([r["crop_box"] for r in report["regions"]], [
            [0, 0, 97, 97], [927, 0, 1024, 97], [0, 543, 97, 640], [927, 543, 1024, 640],
        ])
        default = self.compare(split=False)
        self.assertNotIn("regions", default)
        self.assertEqual(default["crop_box"], report["changed_box"])
        self.assertEqual(len(default["crops"]), 2)

    def test_joins_across_tile_boundaries_and_respects_zero_padding(self):
        self.after.putpixel((0, 0), (0, 0, 0, 255))
        self.after.paste((2, 3, 4, 5), (319, 319, 323, 322))
        self.after.putpixel((1023, 639), (0, 0, 0, 1))
        report = self.compare("--pad", "0")
        expected = [[0, 0, 1, 1], [319, 319, 323, 322], [1023, 639, 1024, 640]]
        for key in ("changed_box", "crop_box"):
            self.assertEqual([r[key] for r in report["regions"]], expected)

    def test_coordinates_follow_display_orientation(self):
        self.after.putpixel((101, 203), (0, 255, 0, 255))
        self.after.putpixel((907, 510), (255, 0, 0, 255))
        report = self.compare("--pad", "11", rotated=True)
        self.assertEqual(report["changed_box"], [101, 203, 908, 511])
        self.assertEqual([r["crop_box"] for r in report["regions"]], [
            [90, 192, 113, 215], [896, 499, 919, 522],
        ])

    def test_fallbacks_keep_all_changes_in_one_pair(self):
        for case in ("dense", "many", "small gain", "overlapping padding"):
            with self.subTest(case=case):
                self.after = self.before.copy()
                if case == "dense":
                    self.after.paste((1, 2, 3, 4), (0, 0, 1024, 640))
                elif case == "many":
                    for i in range(9):
                        self.after.putpixel((100*i, 120), (0, 0, 0, 1))
                    # Must survive even when the grouping scan stops early.
                    self.after.putpixel((970, 630), (0, 0, 0, 1))
                else:
                    self.after.putpixel((120, 100), (0, 0, 0, 1))
                    x = 180 if case == "small gain" else 160
                    self.after.putpixel((x, 100), (0, 0, 0, 1))
                report = self.compare("--pad", "20")
                self.assertEqual(report["strategy"], "single")
                self.assertTrue(report["fallback_reason"])
                self.assertEqual(len(report["regions"]), 1)
                self.assertEqual(report["regions"][0]["changed_box"], report["changed_box"])

    def test_identical_inputs_write_nothing(self):
        report = self.compare()
        self.assertEqual(report["strategy"], "unchanged")
        self.assertIsNone(report["changed_box"])
        self.assertEqual(report["regions"], [])
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
