"""Exercise workspace inventory only on synthetic files."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import workspace
sys.path.pop(0)


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.project = self.base / "project"
        self.project.mkdir()

    def put(self, name, content=b"same"):
        path = self.project / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(content)
        return path

    def test_top_level_logical_sizes_without_content_reads(self):
        self.put("notes", b"a")
        self.put("build/a", b"123")
        self.put("build/test/b", b"123")
        self.put("outputs/result", b"12345")
        with patch.object(workspace, "_fingerprint", side_effect=AssertionError):
            report = workspace.inventory(self.project, limit=2)
        self.assertEqual(report["top"], {"build": 6, "outputs": 5})
        self.assertEqual(report["omitted_top"], 1)
        self.assertEqual((report["logical_bytes"], report["files"]), (12, 4))
        self.assertTrue(report["complete"])
        self.assertNotIn("duplicates", report)

    def test_only_equal_size_candidates_and_stable_content_matches(self):
        a = self.put("原稿/a")
        os.utime(a, (1600000000, 1600000000))
        self.put("build/a", b"diff")
        b = self.put("rollback/a")
        self.put("only", b"larger")
        self.put("empty", b"")
        with patch.object(workspace, "_fingerprint", wraps=workspace._fingerprint) as digest:
            report = workspace.inventory(self.project, duplicates=True)
            self.assertEqual(digest.call_count, 0)
            self.assertEqual(report["duplicates"]["groups"], [])
            report = workspace.inventory(self.project, duplicates=True, min_mib=0)
            self.assertEqual(digest.call_count, 3)
        self.assertTrue(report["complete"])
        self.assertEqual(report["duplicates"]["groups"], [
            {"file_bytes": 4, "copies": 2, "sample_paths": ["rollback/a", "原稿/a"], "omitted_paths": 0}])
        self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_hardlinks_share_one_identity(self):
        path = self.put("original")
        try:
            os.link(path, self.project / "alias")
        except OSError:
            self.skipTest("Filesystem does not support hard links")
        report = workspace.inventory(self.project, duplicates=True, min_mib=0)
        self.assertEqual((report["files"], report["logical_bytes"]), (1, 4))
        self.assertEqual(report["hardlink_aliases"], 1)
        self.assertEqual(report["duplicates"]["hashed_files"], 0)
        self.assertTrue(report["complete"])

    def test_report_alias_only_groups_and_truncated_duplicate_paths(self):
        source = self.put("a/input")
        self.put("b/rollback")
        self.put("c/output")
        self.put("d/copy")
        alias = self.project / "aliases"
        alias.mkdir()
        try:
            os.link(source, alias / "alias")
        except OSError:
            self.skipTest("Filesystem does not support hard links")
        result = workspace.inventory(self.project, duplicates=True, min_mib=0)
        self.assertEqual(result["top"]["aliases"], 0)
        self.assertEqual(result["hardlink_aliases"], 1)
        self.assertEqual(result["logical_bytes"], 16)
        item, = result["duplicates"]["groups"]
        self.assertEqual((item["copies"], item["omitted_paths"]), (4, 1))
        self.assertEqual(len(item["sample_paths"]), 3)

    def test_do_not_follow_directory_links_or_accept_linked_ancestor(self):
        outside = self.base / "outside"
        (outside / "deep").mkdir(parents=True)
        (outside / "deep" / "private").write_bytes(b"secret")
        link = self.project / "outside"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(outside), str(link))
            self.addCleanup(os.rmdir, link)
        else:
            link.symlink_to(outside, target_is_directory=True)
        with patch.object(workspace, "_fingerprint", side_effect=AssertionError):
            result = workspace.inventory(self.project, duplicates=True, min_mib=0)
            self.assertEqual(result["logical_bytes"], 0)
            self.assertFalse(result["complete"])
            self.assertEqual(result["skipped"]["link_or_reparse"], 1)
            for root in (link, link / "deep"):
                with self.assertRaises((ValueError, OSError)):
                    workspace.inventory(root)

    def test_offline_special_and_reparse_attributes(self):
        for flag in (0x1000, 0x40000, 0x400000):
            info = SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=flag)
            self.assertEqual(workspace._excluded(info), "offline")
        info = SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=0x400)
        self.assertEqual(workspace._excluded(info), "link_or_reparse")
        self.assertEqual(workspace._excluded(SimpleNamespace(st_mode=stat.S_IFIFO)), "special")

    def test_changed_file_invalidates_previously_hashed_match(self):
        first = self.put("a")
        self.put("b")
        original = workspace._fingerprint

        def replace_earlier(path, stamp):
            value = original(path, stamp)
            if path.name == "b":
                first.write_bytes(b"changed")
            return value

        with patch.object(workspace, "_fingerprint", side_effect=replace_earlier):
            result = workspace.inventory(self.project, duplicates=True, min_mib=0)
        self.assertFalse(result["complete"])
        self.assertEqual(result["duplicates"]["groups"], [])
        self.assertEqual(result["skipped"]["changed_or_unreadable"], 1)

    def test_read_failure_returns_partial_report(self):
        self.put("a")
        with patch.object(workspace, "_stat", side_effect=PermissionError):
            result = workspace.inventory(self.project)
        self.assertFalse(result["complete"])
        self.assertEqual(result["skipped"]["stat_error"], 1)

    def test_invalid_inputs_rejected_before_scan(self):
        with patch.object(os, "scandir", side_effect=AssertionError):
            for source in ("//server/share", r"\\server\share", "https://host/file", "../other"):
                with self.assertRaises(ValueError):
                    workspace.inventory(source)
            for args in ({"limit": 0}, {"min_mib": -1}, {"limit": 101}):
                with self.assertRaises(ValueError):
                    workspace.inventory(self.project, **args)

    def test_cli_limit_controls_output_only(self):
        for i in range(5):
            self.put(f"{i}/a", b"large")
            self.put(f"{i}/b", b"abcd")
        output = subprocess.check_output([sys.executable, "-B", str(SCRIPTS / "workspace.py"),
                                          str(self.project), "--duplicates", "--min-mib", "0",
                                          "--limit", "1"])
        result = json.loads(output)
        self.assertEqual(result["logical_bytes"], 45)
        self.assertTrue(result["complete"])
        self.assertEqual(result["duplicates"]["omitted_groups"], 1)
        group, = result["duplicates"]["groups"]
        self.assertEqual((group["copies"], group["file_bytes"]), (5, 5))
        self.assertEqual(len(group["sample_paths"]), 3)
        self.assertEqual(group["omitted_paths"], 2)
        self.assertNotIn(str(self.base), output.decode())


if __name__ == "__main__":
    unittest.main()
