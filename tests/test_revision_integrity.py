"""Synthetic counterexamples for reviews that reuse the wrong source version."""

from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import changes
sys.path.pop(0)


BODY = b"".join(f"line {n:03}\r\n".encode() for n in range(100))


class RevisionIntegrityTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.old = Path(folder.name) / "before"
        self.new = Path(folder.name) / "after"

    def run_cli(self, before, after, *args, status=0):
        self.old.write_bytes(before)
        self.new.write_bytes(after)
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "changes.py"), str(self.old), str(self.new), *args],
            capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        if status == 2:
            self.assertEqual(result.stdout, b"")
            self.assertIn(b"--before-sha256", result.stderr)
        else:
            self.assertEqual(result.stderr, b"")
        if status == 1:
            self.assertRegex(result.stdout, rb"^\[use originals: [^\n]+\]\n\Z")
        return result.stdout.decode()

    def test_same_edit_can_have_different_meanings(self):
        for first, other, old, new in (
            ("unit = seconds", "unit = milliseconds", "timeout = 30", "timeout = 60"),
            ("她知道信是假的。", "她以为信是真的。", "她把信交给了他。", "她把信藏了起来。"),
        ):
            hunks = []
            for premise in (first, other):
                base = (premise + "\n").encode() + BODY
                before, after = base + old.encode(), base + new.encode()
                result = self.run_cli(before, after)
                header, hunk = result.split("@@ -", 1)
                self.assertIn("before_check=unchecked", header)
                self.assertIn("hunks=1 unchanged_lines_omitted=98", header)
                self.assertIn("before_sha256=" + sha256(before).hexdigest(), header)
                self.assertIn("after_sha256=" + sha256(after).hexdigest(), header)
                self.assertIn("Reread originals", header)
                self.assertNotIn(premise, hunk)
                hunks.append(hunk)
            self.assertEqual(*hunks)

    def test_digest_binds_next_review_and_catches_stale_identical_snapshots(self):
        reviewed = b"\xef\xbb\xbf" + BODY + b"reviewed"
        first = self.run_cli(BODY, reviewed)
        recorded = first.split("after_sha256=")[1].splitlines()[0]
        args = ["--before-sha256", recorded.upper()]
        second = self.run_cli(reviewed, reviewed + b"\n", *args)
        self.assertIn("before_check=matched", second)
        self.assertIn("before_sha256=" + recorded, second)
        self.assertEqual(self.run_cli(reviewed, reviewed, *args), "[identical]\n")
        for wrong in (reviewed[3:], reviewed.replace(b"\r\n", b"\n"), reviewed.replace(b"001", b"002")):
            for after in (wrong, wrong + b"\n"):
                out = self.run_cli(wrong, after, *args, status=1)
                self.assertIn("BEFORE SHA-256 mismatch", out)

    def test_reject_malformed_digests(self):
        for bad in ("", "f" * 63, "g" * 64, "0" * 64 + " "):
            self.run_cli(BODY, BODY, "--before-sha256", bad, status=2)

    def test_all_hunks_and_header_fit_or_none_are_emitted(self):
        after = b"one\ntwo\n" + BODY.replace(b"line 075\r\n", b"")
        report = self.run_cli(BODY, after, "--context", "0")
        self.assertIn("hunks=2 unchanged_lines_omitted=99", report)
        self.assertEqual(report.count("@@ -"), 2)
        out = self.run_cli(BODY, after, "--context", "0", "--max-bytes",
                           str(len(report.encode()) - 1), status=1)
        self.assertIn("budget", out)

    def test_files_must_stay_stable_through_the_last_hunk(self):
        original = changes.hunks

        def concurrent_edit(*args):
            yield from original(*args)
            target.write_bytes(b"changed while formatting the output")

        for target in (self.old, self.new):
            self.old.write_bytes(BODY)
            self.new.write_bytes(BODY + b"new line\n")
            with patch.object(changes, "hunks", concurrent_edit):
                with self.assertRaises(changes.SourceChanged):
                    changes.compare(self.old, self.new, 3, 8192)


if __name__ == "__main__":
    unittest.main()
