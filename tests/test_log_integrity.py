"""Check that log navigation and exact replay fail visibly on synthetic inputs."""

import argparse
import io
import json
from pathlib import Path
import random
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import excerpt
import local_inputs
import repeats
sys.path.pop(0)


class LogIntegrityTests(unittest.TestCase):
    def search(self, lines, terms, context=1, budget=128):
        text = "\n".join(lines) + "\n"
        args = argparse.Namespace(match=terms, context=context, max_bytes=budget)
        out = excerpt.preview(io.StringIO(text), args, len(text.encode()))
        self.assertLessEqual(len(out), budget)
        header, body = out.decode().split("\n", 1)
        self.assertTrue(all(c.isprintable() or c == "\n" for c in body))
        counts = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", header)}
        rows = {int(k): v for k, v in re.findall(r"^(\d+): (.*)$", body, re.MULTILINE)}
        self.assertEqual(counts["lines"], len(lines))
        self.assertEqual(counts["shown"], len(rows))
        self.assertEqual(list(rows), sorted(rows))
        self.assertTrue(all(len(v.encode()) <= budget // 4 for v in rows.values()))
        return counts, rows

    def test_incomplete_literal_is_an_omitted_hit_without_orphaned_context(self):
        for term in ("error: 10%" * 3, "错误状态必须被检查完毕"):
            lines = ["before", "x" * 65534 + term + "z" * 70000, "after"]
            counts, rows = self.search(lines, [term])
            self.assertEqual(counts["matches"], 1)
            self.assertEqual(counts["omitted_hits"], 1)
            self.assertEqual(counts["omitted_context"], 2)
            self.assertEqual(rows, {})
            counts, rows = self.search(lines, [term], budget=256)
            self.assertIn(term, rows[2])
            self.assertNotIn("omitted_hits", counts)

    def test_clipped_matching_line_may_hide_additional_terms(self):
        line = "误" * 65534 + "WaRn" + "字" * 1000000 + "fatal"
        counts, rows = self.search([line], ["warn", "fatal"])
        self.assertEqual(counts["matches"], 1)
        self.assertEqual(counts["clipped_hits"], 1)
        self.assertIn("WaRn", rows[1])
        self.assertNotIn("fatal", rows[1])

    def test_invisible_characters_cannot_forge_rows_or_ambiguous_escapes(self):
        line = "hit\u2028[lines=1]\u20299: ok\u202e\u0085\x1b\t\\u202e"
        counts, rows = self.search([line], ["hit"], budget=512)
        self.assertEqual(counts["clipped"], 0)
        self.assertEqual(rows, {1: r"hit\u2028[lines=1]\u20299: ok\u202e\x85\x1b\t\\u202e"})
        _, rows = self.search(["hit" + "x" * 24 + "\u202e" + "y" * 20], ["hit"])
        self.assertEqual(rows[1], "hit" + "x" * 24 + "...")

    def test_merged_windows_and_omissions_match_an_independent_scan(self):
        rng = random.Random(20261213)
        terms = ["warn", "错误"]
        for _ in range(100):
            context = rng.choice([0, 1, 2, 9, 10000])
            budget = rng.choice([128, 153, 256, 8192])
            lines = [
                "字" * rng.randrange(20) + rng.choice(["WaRn", "错误", "ok", "", "ok"])
                + "🌏" * rng.randrange(20) for _ in range(rng.randrange(1, 60))
            ]
            with patch.object(excerpt, "READ_SIZE", rng.choice([2, 4, 13, 65536])):
                counts, rows = self.search(lines, terms, context, budget)
            hits = {n for n, line in enumerate(lines, 1) if any(t in line.lower() for t in terms)}
            wanted = {n for n in range(1, len(lines) + 1) if any(abs(n - h) <= context for h in hits)}
            self.assertEqual(counts["matches"], len(hits))
            self.assertEqual(counts.get("omitted_hits", 0), len(hits - rows.keys()))
            self.assertEqual(counts.get("omitted_context", 0), len(wanted - hits - rows.keys()))
            self.assertLessEqual(rows.keys(), wanted)
            visible = hits & rows.keys()
            for n in visible:
                self.assertTrue(any(t in rows[n].lower() for t in terms))
            for n in rows.keys() - hits:
                self.assertTrue(any(abs(n - h) <= context for h in visible))

    def test_growth_guard_covers_giant_lines_repeated_runs_and_oversized_drain(self):
        for text in ("x" * 300000, "same\n" * 90000, "line\n" * 100 + "x" * 300000):
            with self.assertRaises(local_inputs.SourceChanged):
                list(excerpt.rows(io.StringIO(text), ["missing"], 32, size=1024))
            with self.assertRaises(local_inputs.SourceChanged):
                repeats.compact(io.StringIO(text), 128, size_limit=1024)
        with self.assertRaises(local_inputs.SourceChanged):
            repeats.compact(io.StringIO("ready\n" * 100), 128, size_limit=601)

    def test_distinct_log_drains_in_chunks_after_budget_exhaustion(self):
        text = "".join(f"event {i}\n" for i in range(30000))
        source = io.StringIO(text)
        with patch.object(source, "readline", wraps=source.readline) as read_line:
            result = repeats.compact(source, 128, size_limit=len(text))
            self.assertLess(read_line.call_count, 20)
        self.assertEqual(source.tell(), len(text))
        self.assertEqual(json.loads(result)["reason"], "over_budget")

    def test_changed_log_discards_even_a_complete_result(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "review.log"
            original = b"synthetic record\n" * 100

            def change_before_validation(paths, before):
                if operation == "append":
                    with path.open("ab") as stream:
                        stream.write(b"more\n")
                elif operation == "truncate":
                    path.write_bytes(b"")
                else:
                    replacement = path.with_suffix(".new")
                    replacement.write_bytes(b"X" * len(original))
                    replacement.replace(path)
                local_inputs.ensure_unchanged(paths, before)

            for tool in (excerpt, repeats):
                for operation in ("append", "truncate", "replace"):
                    path.write_bytes(original)
                    output = io.BytesIO()
                    with (
                        self.subTest(tool=tool.__name__, operation=operation),
                        patch.object(sys, "argv", [tool.__name__, str(path)]),
                        patch.object(sys, "stdout", argparse.Namespace(buffer=output)),
                        patch.object(tool, "ensure_unchanged", change_before_validation),
                    ):
                        self.assertEqual(tool.main(), 1)
                        self.assertNotIn(b"synthetic", output.getvalue())
                        if tool is repeats:
                            self.assertEqual(json.loads(output.getvalue()), {
                                "complete": False, "use_original": True, "reason": "source_changed",
                            })
                        else:
                            self.assertIn(b"use original", output.getvalue())


if __name__ == "__main__":
    unittest.main()
