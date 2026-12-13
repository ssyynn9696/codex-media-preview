"""Sample RGB previews from a local, self-contained video using FFmpeg."""

import json
import math
import shutil
import subprocess
from fractions import Fraction
from io import BytesIO
from pathlib import Path

from PIL import Image


_FORMATS = {".mp4": "mov", ".mov": "mov", ".mkv": "matroska", ".webm": "matroska"}
_MAX_PIXELS = 8192 * 4320
_INVALID = "Cannot decode video. Use a self-contained MP4, MOV, MKV or WebM file."


def _run(tool: str, args: list[str]) -> bytes:
    executable = shutil.which(tool)
    if not executable:
        raise ValueError(f"Missing {tool}. Install FFmpeg with ffmpeg and ffprobe on PATH.")
    try:
        return subprocess.run(
            [executable, "-v", "error", *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=15,
        ).stdout
    except subprocess.TimeoutExpired:
        raise ValueError(f"{tool} timed out. Try a shorter or smaller video.") from None
    except subprocess.CalledProcessError:
        raise ValueError(_INVALID) from None
    except OSError:
        raise ValueError(f"Cannot run {tool}. Check your FFmpeg installation.") from None


def _probe(options: list[str], path: Path) -> tuple[float, float]:
    data = _run("ffprobe", [
        *options, "-select_streams", "V", "-show_entries",
        "stream=duration,width,height,avg_frame_rate,r_frame_rate,color_transfer:format=duration",
        "-of", "json", "-i", str(path),
    ])
    try:
        info = json.loads(data)
        streams = info["streams"]
        stream = streams[0]
        duration = float(stream.get("duration") or info["format"]["duration"])
        width, height = stream["width"], stream["height"]
    except (ValueError, TypeError, KeyError, IndexError):
        raise ValueError("Use a file with a video stream and a known duration.") from None
    if len(streams) != 1:
        raise ValueError("Multiple video streams. Inspect the intended tracks in the original.")
    if stream.get("color_transfer") in {"smpte2084", "arib-std-b67", "smpte428"}:
        raise ValueError("HDR or cinema transfer. Review the original in a compatible viewer.")
    if not math.isfinite(duration) or duration <= 0 or min(width, height) < 1:
        raise ValueError(_INVALID)
    if width * height > _MAX_PIXELS:
        raise ValueError("Video exceeds the 8K pixel limit. Use a smaller copy.")
    try:
        fps = float(Fraction(stream.get("avg_frame_rate", "0")))
        nominal = float(Fraction(stream.get("r_frame_rate", "0")))
    except (ValueError, TypeError, OverflowError, ZeroDivisionError):
        fps = nominal = 0.0
    # A seek during a held frame may land on a much later scene. Matching
    # rates alone cannot prove fixed cadence, so bound each seek below too.
    if fps <= 0 or nominal <= 0 or not math.isclose(fps, nominal, rel_tol=0.01):
        raise ValueError("Uncertain or variable frame timing. Review continuous original footage.")
    return duration, fps


def sample_video(path: Path, count: int, max_edge: int) -> list[tuple[float, Image.Image]]:
    """Return 1–12 (requested seconds, RGB image) pairs at interval midpoints."""
    if type(count) is not int or not 1 <= count <= 12:
        raise ValueError("Choose a frame count from 1 to 12.")
    if type(max_edge) is not int or not 1 <= max_edge <= 2048:
        raise ValueError("Choose a maximum edge from 1 to 2048 pixels.")
    demuxer = _FORMATS.get(path.suffix.lower())
    if not demuxer or path.as_posix().startswith("//"):
        raise ValueError("Choose a local MP4, MOV, MKV or WebM file.")
    try:
        path = path.resolve(strict=True)
        if path.as_posix().startswith("//") or not path.is_file():
            raise ValueError("Choose a regular local video file.")
    except (OSError, RuntimeError):
        raise ValueError("Check that the local video file exists and is readable.") from None

    # Force the container reader even if a playlist has been renamed to .mp4.
    options = [
        "-protocol_whitelist", "file", "-f", demuxer, "-threads", "1",
        "-max_alloc", str(256 << 20), "-max_pixels", str(_MAX_PIXELS), "-max_streams", "64",
    ]
    if demuxer == "mov":
        options.extend(["-enable_drefs", "0", "-use_absolute_path", "0"])
    duration, fps = _probe(options, path)

    # Fit the display aspect ratio inside both the source dimensions and max_edge.
    w, h = f"min(iw,{max_edge})", f"min(ih,{max_edge})"
    scale = (f"scale='max(1,round(min({w},{h}*dar)))':"
             f"'max(1,round(min({h},{w}/dar)))',setsar=1")
    frames = []
    for index in range(count):
        seconds = duration * (index + 0.5) / count
        # Seeking between frames can skip the last frame of very short clips.
        seek = math.floor(seconds * fps) / fps
        data = _run("ffmpeg", [
            "-nostdin", "-xerror", *options, "-ss", f"{seek:.6f}", "-i", str(path),
            "-map", "0:V:0", "-t", f"{1.5 / fps:.6f}", "-frames:v", "1", "-vf", scale, "-threads", "1",
            "-c:v", "ppm", "-f", "image2pipe", "pipe:1",
        ])
        try:
            with Image.open(BytesIO(data), formats=["PPM"]) as frame:
                frames.append((seconds, frame.convert("RGB")))
        except OSError:
            raise ValueError("No usable frame near the requested time. Review original footage.") from None
    return frames
