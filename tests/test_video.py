"""All clips in these tests are temporary synthetic FFmpeg test patterns."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"))
import video_frames
sys.path.pop(0)


class ValidationTests(unittest.TestCase):
    def test_size_and_count_limits(self):
        for count in (0, 13, -1, 1.5, True):
            with self.subTest(count=count), self.assertRaisesRegex(ValueError, "1 to 12"):
                video_frames.sample_video(Path("unused.mp4"), count, 128)
        for edge in (0, 2049, 1.5):
            with self.subTest(edge=edge), self.assertRaisesRegex(ValueError, "2048"):
                video_frames.sample_video(Path("unused.mp4"), 1, edge)

    def test_local_regular_files_only(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            directory = root / "directory.mp4"
            directory.mkdir()
            playlist = root / "playlist.m3u8"
            playlist.touch()
            with patch.object(subprocess, "run") as run:
                for path in (root / "missing.mov", directory, playlist):
                    with self.subTest(path=path.name), self.assertRaises(ValueError):
                        video_frames.sample_video(path, 1, 128)
                run.assert_not_called()

    def test_missing_tools_and_timeout(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.mp4"
            path.touch()
            with patch.object(shutil, "which", return_value=None):
                with self.assertRaisesRegex(ValueError, "Install FFmpeg"):
                    video_frames.sample_video(path, 1, 128)
            with patch.object(shutil, "which", return_value="ffprobe"), patch.object(
                subprocess, "run", side_effect=subprocess.TimeoutExpired("ffprobe", 15)
            ):
                with self.assertRaisesRegex(ValueError, "timed out"):
                    video_frames.sample_video(path, 1, 128)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requires FFmpeg")
class SamplingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def clip(self, suffix=".mp4", rate=10, sar=1):
        path = self.root / ("-test clip" + suffix)
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
            f"testsrc2=size=160x120:rate={rate}:duration=2",
            "-vf", f"setsar={sar}", "-c:v", "mpeg4", str(path),
        ], check=True, timeout=15)
        return path

    def test_midpoints_and_rgb(self):
        path = self.clip(".MP4")
        frames = video_frames.sample_video(path, 4, 100)
        self.assertEqual([t for t, _ in frames], [0.25, 0.75, 1.25, 1.75])
        for _, image in frames:
            self.assertEqual(image.size, (100, 75))
            self.assertEqual(image.mode, "RGB")
        self.assertEqual(len({im.tobytes() for _, im in frames}), 4)
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_matroska_duration_and_no_upscaling(self):
        frames = video_frames.sample_video(self.clip(".mkv"), 1, 2048)
        self.assertEqual(frames[0][0], 1.0)
        self.assertEqual(frames[0][1].size, (160, 120))

    def test_display_aspect_ratio(self):
        frames = video_frames.sample_video(self.clip(".mov", sar=2), 1, 256)
        self.assertEqual(frames[0][1].size, (160, 60))

    def test_low_frame_rate(self):
        frames = video_frames.sample_video(self.clip(rate=1), 2, 160)
        self.assertEqual([t for t, _ in frames], [0.5, 1.5])
        self.assertNotEqual(frames[0][1].tobytes(), frames[1][1].tobytes())

    def test_invalid_video(self):
        path = self.root / "invalid.mp4"
        path.write_bytes(b"#EXTM3U\n#EXTINF:1,\nmissing.ts\n")
        with self.assertRaisesRegex(ValueError, "video"):
            video_frames.sample_video(path, 1, 128)


if __name__ == "__main__":
    unittest.main()
