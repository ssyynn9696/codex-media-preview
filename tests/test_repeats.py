"""Exercise the local, reversible line grouping CLI with synthetic files."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts" / "repeats.py"


class RepeatsTests(unittest.TestCase):
    def run_cli(self, data, limit=None, status=0):
        raw = data.encode() if isinstance(data, str) else data
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "日志 文件.txt"
            path.write_bytes(raw)
            command = [sys.executable, str(SCRIPT), str(path)]
            if limit is not None:
                command.extend(["--max-bytes", str(limit)])
            result = subprocess.run(command, capture_output=True, timeout=20)
            self.assertEqual(path.read_bytes(), raw)
        self.assertEqual(result.returncode, status, result.stderr)
        if status:
            self.assertEqual(result.stdout, b"")
            self.assertTrue(result.stderr)
            return
        self.assertEqual(result.stderr, b"")
        out = result.stdout
        self.assertLessEqual(len(out), limit if limit is not None else 8192)
        self.assertTrue(out.endswith(b"\n"))
        self.assertTrue(out[:-1].decode("utf-8").isprintable())
        record = json.loads(out)
        if record["complete"]:
            self.assertLess(len(out), len(raw))
            restored = "".join(line * count for count, line in record["runs"])
            self.assertEqual(restored.encode(), raw)
        return out

    def assert_fallback(self, data, reason, limit=None):
        self.assertEqual(json.loads(self.run_cli(data, limit)), {
            "complete": False, "use_original": True, "reason": reason,
        })

    def test_numbered_source_positions(self):
        data = b"ready\n" * 99 + b"delayed\r\n" + b"ready\n" * 106 + b"delayed"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "source.log"
            path.write_bytes(data)
            report = subprocess.check_output([sys.executable, "-B", str(SCRIPT), str(path), "--numbered"])
            groups = json.loads(report)["numbered_runs"]
            self.assertEqual([g[0] for g in groups], [1, 100, 101, 207])
            self.assertEqual(b"".join(text.encode() * count for _, count, text in groups), data)
            self.assertLess(len(report), len(data))

    def test_exact_runs_preserve_bom_order_and_endings(self):
        runs = [
            [1, "\ufeffok\n"], [250, "ok\n"], [1, "OK\n"], [1, "ok \n"],
            [2, "ok\r\n"], [3, "ok\r"], [1, "error 1\n"], [1, "error 2\n"],
            [2, "\n"], [20, "ok\n"], [1, "ok"],
        ]
        text = "".join(line * count for count, line in runs)
        out = self.run_cli(text)
        self.assertEqual(json.loads(out), {"complete": True, "runs": runs})
        self.assertEqual(self.run_cli(text), out)

    def test_escapes_controls_and_preserves_literal_json(self):
        line = '["中文",42]\\n\t\x1b[31m\x7f\x85\u202e😀\n'
        out = self.run_cli(line * 100)
        self.assertEqual(json.loads(out)["runs"], [[100, line]])

    def test_empty_unique_or_too_little_saved(self):
        # At 19 copies both the source and the full JSON would be 38 bytes.
        for data in ("", "a\na\n", "a\nb\n" * 50, "x\n" * 19):
            self.assert_fallback(data, "not_smaller")
        self.assertTrue(json.loads(self.run_cli("x\n" * 20))["complete"])

    def test_exact_byte_budget_including_framing_and_final_lf(self):
        text = ("待機中" * 20 + "\n") * 30 + "完成"
        size = len(self.run_cli(text))
        self.assertTrue(json.loads(self.run_cli(text, size))["complete"])
        self.assert_fallback(text, "over_budget", size - 1)

    def test_oversize_never_returns_partial_runs(self):
        self.assert_fallback("ok\n" * 1000 + "x" * 3_000_000, "over_budget", 128)
        self.assert_fallback("".join(f"message {i}\n" for i in range(3000)), "over_budget")
        line = "x" * 70000 + "\r\n"
        self.assertEqual(json.loads(self.run_cli(line * 3, 71000))["runs"], [[3, line]])

    def test_invalid_text_even_after_budget_and_invalid_limit(self):
        for bad in (b"\xff", b"\0"):
            self.run_cli(b"x" * 200000 + bad, 128, status=2)
        self.run_cli("ok\n" * 100, 127, status=2)


if __name__ == "__main__":
    unittest.main()
