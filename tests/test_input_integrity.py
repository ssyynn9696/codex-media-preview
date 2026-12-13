"""Source integrity checks use disposable, synthetic files."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import local_inputs
import measure
sys.path.pop(0)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.a, self.b = (Path(temp.name) / name for name in ("first.log", "second.log"))
        self.a.write_bytes(b"alpha")
        self.b.write_bytes(b"gamma")

    def test_same_length_overwrite_and_replace(self):
        paths = [self.a, self.b]
        start = local_inputs.snapshot(paths)
        self.a.write_bytes(b"other")
        # Explicitly advance mtime even on filesystems with coarse clocks.
        os.utime(self.a, ns=(start[0].st_atime_ns, start[0].st_mtime_ns + 3_000_000_000))
        with self.assertRaises(local_inputs.SourceChanged):
            local_inputs.ensure_unchanged(paths, start)
        start = local_inputs.snapshot([self.b])
        os.utime(self.a, ns=(start[0].st_atime_ns, start[0].st_mtime_ns))
        os.replace(self.a, self.b)
        if self.b.stat().st_ino != start[0].st_ino:
            with self.assertRaises(local_inputs.SourceChanged):
                local_inputs.ensure_unchanged([self.b], start)

    def test_reading_is_fine_but_disappearing_is_not(self):
        start = local_inputs.snapshot([self.a])
        self.a.read_bytes()
        local_inputs.ensure_unchanged([self.a], start)
        self.a.unlink()
        with self.assertRaises(local_inputs.SourceChanged):
            local_inputs.ensure_unchanged([self.a], start)

    def test_input_changes_during_comparison(self):
        real = measure.file_hash

        def racing(path):
            if path == self.b:
                self.a.write_bytes(b"replaced by next revision")
            return real(path)
        with patch.object(measure, "file_hash", side_effect=racing):
            with self.assertRaises(local_inputs.SourceChanged):
                measure.compare([str(self.a)], [str(self.b)], True)

    def test_fingerprints_in_input_order_when_requested(self):
        def run(*args):
            return json.loads(subprocess.check_output(
                [sys.executable, "-B", str(SCRIPTS / "measure.py"), str(self.a), str(self.b), *args]
            ))["inputs"]
        self.assertNotIn("sha256", run())
        digests = run("--sha256")["sha256"]
        self.assertEqual(digests, [hashlib.sha256(path.read_bytes()).hexdigest() for path in (self.a, self.b)])
        self.assertNotEqual(digests[0], digests[1])

    def test_hashing_stops_at_the_initial_extent(self):
        for size in (0, 4, 6):
            with self.subTest(size=size), patch.object(measure.os, "fstat") as initial:
                initial.return_value.st_size = size
                with self.assertRaises(local_inputs.SourceChanged):
                    measure.file_hash(self.a)

    def test_reject_non_files_before_open(self):
        for value in [str(self.a.parent), "https://example.invalid/path", "//example/share", r"\\example\share"]:
            with self.assertRaises(ValueError):
                local_inputs.local_file(value)


if __name__ == "__main__":
    unittest.main()
