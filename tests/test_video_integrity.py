"""Verify the limits of still samples on synthetic footage."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"))
import video_frames
sys.path.pop(0)


class TransferTests(unittest.TestCase):
    def test_incompatible_transfers_require_original(self):
        for transfer in ("smpte2084", "arib-std-b67", "smpte428"):
            stream = {"width": 160, "height": 90, "duration": "2", "color_transfer": transfer}
            probe = json.dumps({"streams": [stream]}).encode()
            with self.subTest(transfer=transfer), patch.object(video_frames, "_run", return_value=probe):
                with self.assertRaisesRegex(ValueError, "compatible viewer"):
                    video_frames._probe([], Path("unused.mp4"))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requires FFmpeg")
class VideoIntegrityTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "example.mp4"

    def clip(self, *options):
        subprocess.run([
            "ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i",
            "color=c=black:size=160x90:duration=2:rate=10", *options, "-c:v", "mpeg4",
            str(self.path)
        ], check=True, timeout=15)

    def test_multiple_tracks_are_not_silently_discarded(self):
        self.clip("-f", "lavfi", "-i", "color=c=white:size=160x90:duration=2:rate=10",
                  "-map", "0:v", "-map", "1:v")
        with self.assertRaisesRegex(ValueError, "Multiple video streams"):
            video_frames.sample_video(self.path, 1, 120)

    def test_variable_timing_with_a_long_hold(self):
        # Keep frame 0 on screen for six seconds before rapid changes.
        self.clip("-vf", "setpts=if(eq(N\\,0)\\,0\\,60+(N-1)*2)", "-fps_mode", "vfr")
        with self.assertRaisesRegex(ValueError, "timing"):
            video_frames.sample_video(self.path, 6, 120)

    def test_sparse_samples_can_miss_a_flash(self):
        self.clip("-vf", "drawbox=color=white:t=fill:enable='eq(n,10)'")
        # Decode the complete clip independently, using one luma value for each solid frame.
        frames = subprocess.check_output([
            "ffmpeg", "-v", "error", "-nostdin", "-i", str(self.path), "-vf", "scale=1:1",
            "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"
        ], timeout=15)
        self.assertEqual(len(frames), 20)
        self.assertEqual([i for i, level in enumerate(frames) if level > 200], [10])
        samples = video_frames.sample_video(self.path, 4, 120)
        self.assertTrue(all(image.convert("L").getextrema()[1] < 20 for _, image in samples))
        self.assertEqual(len(samples), 4)


if __name__ == "__main__":
    unittest.main()
