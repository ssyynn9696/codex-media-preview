"""Run the local comparison CLI on synthetic, disposable snapshots."""

import ast
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts" / "changes.py"
FILL = "".join(f"正文第 {i} 行\n" for i in range(100))


class ChangeTests(unittest.TestCase):
    def run_cli(self, before, after, *args, status=0):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "原 稿", Path(folder) / "修订"
            for path, data in ((a, before), (b, after)):
                path.write_bytes(data if isinstance(data, bytes) else data.encode())
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(a), str(b), *args],
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, status, result.stderr)
            self.assertEqual(a.read_bytes(), before if isinstance(before, bytes) else before.encode())
            self.assertEqual(b.read_bytes(), after if isinstance(after, bytes) else after.encode())
            out = result.stdout.decode("utf-8")
            if status == 2:
                self.assertEqual(out, "")
                self.assertTrue(result.stderr)
            else:
                self.assertEqual(result.stderr, b"")
                if status == 1:
                    self.assertRegex(out, r"^\[use originals: [^\n]+\]\n\Z")
            return out

    def check_replay(self, before, after, out):
        """Apply every quoted hunk to BEFORE and recover AFTER byte for byte."""
        old = before.encode().splitlines(keepends=True)
        new = []
        end = 0
        groups = re.split(r"^@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n", out, flags=re.M)
        self.assertTrue(groups[0].startswith("[changes]"))
        for idx in range(1, len(groups), 5):
            first, removed, second, added = map(int, groups[idx:idx + 4])
            start = first - (removed > 0)
            self.assertGreaterEqual(start, end)
            new.extend(old[end:start])
            self.assertEqual(len(new), second - (added > 0))
            left, right = [], []
            for row in groups[idx + 4].splitlines():
                self.assertIn(row[0], " +-")
                data = ast.literal_eval(row[1:]).encode()
                if row[0] != "+":
                    left.append(data)
                if row[0] != "-":
                    right.append(data)
            end = start + removed
            self.assertEqual(left, old[start:end])
            self.assertEqual(len(right), added)
            new.extend(right)
        self.assertEqual(b"".join(new + old[end:]), after.encode())

    def test_bom_tabs_quotes_endings_and_missing_final_newline(self):
        before = "\ufeff标题 \t\r\n" + FILL + "结尾\n"
        after = "标题\t \n" + FILL.replace("第 50 行\n", "'\\' 新内容\r") + "结尾"
        out = self.run_cli(before, after)
        self.assertIn(r"\ufeff标题 \t\r\n", out)
        self.assertIn("@@ -49,7 +49,7 @@", out)
        self.assertIn("+'结尾'\n", out)
        self.check_replay(before, after, out)

    def test_insert_delete_move_zero_and_overlapping_context(self):
        before = FILL + "尾行\n"
        after = "尾行\n" + FILL.replace("第 10 行", "再见").replace("第 14 行", "你好")
        out = self.run_cli(before, after, "--context", "0")
        self.assertIn("@@ -0,0 +1,1 @@", out)
        self.assertIn("@@ -101,1 +101,0 @@", out)
        self.check_replay(before, after, out)
        out = self.run_cli(before, after)
        self.assertEqual(out.count("@@ -"), 3)
        self.check_replay(before, after, out)

    def test_budget_exact_boundary_and_no_partial_hunks(self):
        after = FILL.replace("第 1 行", "甲" * 30).replace("第 90 行", "乙" * 30)
        size = len(self.run_cli(FILL, after).encode())
        self.run_cli(FILL, after, "--max-bytes", str(size))
        out = self.run_cli(FILL, after, "--max-bytes", str(size - 1), status=1)
        self.assertIn("budget", out)
        self.assertIn("smaller", self.run_cli("a\n", "b\n", status=1))

    def test_identical_and_unsupported_inputs(self):
        self.assertEqual(self.run_cli(FILL, FILL), "[identical]\n")
        self.assertEqual(self.run_cli("", ""), "[identical]\n")
        for bad in (b"x\0", b"y\xff", b"\x1b[2J", b"x" * (2 * 1024 * 1024 + 1), b"\n" * 100001):
            self.run_cli(FILL, bad, status=1)
        self.run_cli(FILL, FILL, "--context", "-1", status=2)
        self.run_cli(FILL, FILL, "--max-bytes", "127", status=2)

    def test_repetitive_files_have_bounded_work(self):
        repeat = "a\n" * 49999
        before = repeat + "b\n" + repeat
        after = repeat + "c\n" + repeat
        self.check_replay(before, after, self.run_cli(before, after))
        out = self.run_cli("b\n" + repeat + "b", "c\n" + repeat + "c", status=1)
        self.assertIn("expensive", out)

    def test_same_path_or_unavailable_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "before.txt"
            path.write_bytes(FILL.encode())
            for target, status in ((path, 1), (folder, 2), (Path(folder) / "missing", 2)):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), str(path), str(target)],
                    capture_output=True, timeout=10,
                )
                self.assertEqual(result.returncode, status)
                if status == 1:
                    self.assertIn(b"use originals", result.stdout)
                else:
                    self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
