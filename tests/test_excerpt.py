"""Black-box tests for the dependency-free text preview."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts" / "excerpt.py"


class ExcerptTests(unittest.TestCase):
    def run_cli(self, content, *args, status=0):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "构建 日志.txt"
            raw = content.encode() if isinstance(content, str) else content
            path.write_bytes(raw)
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(path), *args],
                capture_output=True, timeout=20,
            )
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(result.returncode, status, result.stderr)
            if status:
                self.assertEqual(result.stdout, b"")
                self.assertTrue(result.stderr)
            else:
                self.assertEqual(result.stderr, b"")
            return result.stdout.decode("utf-8")

    def test_head_tail_bom_newlines_and_overlap(self):
        text = "\ufeff甲\r\n乙\r\n丙\r\n丁"
        out = self.run_cli(text, "--head", "1", "--tail", "1")
        self.assertEqual(out, "[lines=4 shown=2 clipped=0]\n1: 甲\n...\n4: 丁\n")
        self.assertEqual(self.run_cli(text).splitlines()[1:], ["1: 甲", "2: 乙", "3: 丙", "4: 丁"])

    def test_multiple_keywords_include_warnings_and_count_each_line_once(self):
        text = "passed\nWarning: line wrap\nerror: test failure\npassed"
        out = self.run_cli(text, "--match", "error", "--match", "warn", "--match", "fail", "--context", "0")
        self.assertIn("matches=2", out)
        self.assertIn("2: Warning: line wrap", out)
        self.assertIn("3: error: test failure", out)

    def test_literal_case_insensitive_merged_context(self):
        text = "outside\na\nERR[1].\nb\nerr[1].\nc\nerr1X\n"
        out = self.run_cli(text, "--match", "Err[1].", "--context", "1")
        self.assertIn("lines=7 matches=2 shown=5 clipped=0", out)
        self.assertEqual(out.splitlines()[1:], ["...", "2: a", "3: ERR[1].", "4: b", "5: err[1].", "6: c", "..."])

    def test_no_matches_empty_and_zero_counts(self):
        self.assertEqual(self.run_cli(""), "[lines=0 shown=0 clipped=0]\n")
        self.assertIn("matches=0 shown=0", self.run_cli("a\nb", "--match", "ab"))
        self.assertIn("shown=0", self.run_cli("abc", "--head", "0", "--tail", "0"))

    def test_late_hit_across_chunk_boundary_and_giant_unterminated_line(self):
        text = "未" * 65534 + "错误Failure" + "字" * 1_000_000
        out = self.run_cli(text, "--match", "错误failure", "--max-bytes", "128")
        self.assertIn("lines=1 matches=1 shown=1 clipped=1", out)
        self.assertIn("...错误Failure", out)
        self.assertLessEqual(len(out.encode()), 128)

    def test_budget_includes_gaps_summary_and_multibyte_text(self):
        text = "".join(f"第{i}行" + "中文" * 90 + "\n" for i in range(1, 101))
        for limit in (128, 251, 512, 8192):
            with self.subTest(limit=limit):
                out = self.run_cli(text, "--max-bytes", str(limit))
                self.assertLessEqual(len(out.encode()), limit)
                self.assertIn("1: 第1行", out)
                self.assertIn("100: 第100行", out)
                self.assertIn("\n...\n", out)

    def test_prioritize_matches_and_count_omitted_hits(self):
        text = ("context" * 100 + "\n") * 20 + "hit\n" * 60
        out = self.run_cli(text, "--match", "hit", "--max-bytes", "128", "--context", "20")
        self.assertIn("matches=60", out)
        self.assertIn("21: hit", out)
        self.assertLessEqual(len(out.encode()), 128)

    def test_binary_rejection_control_characters_and_invalid_options(self):
        for bad in (b"begin\n" * 15000 + b"\0", b"begin\n\xff"):
            self.run_cli(bad, status=2)
        self.assertNotIn("\x1b", self.run_cli("\x1b[2J"))
        for args in (("--match", ""), ("--head", "-1"), ("--max-bytes", "127")):
            self.run_cli("test", *args, status=2)


if __name__ == "__main__":
    unittest.main()
