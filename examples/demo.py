"""Reproduce local file-size comparisons with synthetic inputs only."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"


def run(tool, *args):
    return subprocess.check_output([sys.executable, "-B", str(SCRIPTS / tool), *map(str, args)])


def main():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        before, after = root / "before.png", root / "after.png"
        canvas = Image.new("RGB", (2400, 1440), "#f9f9f9")
        draw = ImageDraw.Draw(canvas)
        for i in range(50):
            x, y = 56 + 230 * (i % 10), 40 + 270 * (i // 10)
            draw.rounded_rectangle((x, y, x+198, y+232), 10, fill="#dde8ea")
            draw.text((x+14, y+25), f"Item {i+1}", fill="#39454f", font_size=20)
        canvas.save(before)
        draw.ellipse((202, 58, 230, 86), fill="#e88138")
        canvas.save(after)
        diff = json.loads(run("preview.py", "diff", before, after, "--out", root))
        crops = [item["file"] for item in diff["crops"]]
        report = json.loads(run("measure.py", before, after, "--compare", *crops))
        log = root / "build.log"
        log.write_bytes(b"check passed\n" * 20000 + b"error: missing asset\n" + b"done\n")
        excerpt = run("excerpt.py", log, "--match", "error")
        print(json.dumps({
            "unit": "local bytes",
            "screenshots": report["inputs"]["bytes"],
            "region_pair": report["review"]["bytes"],
            "change_xyxy": diff["changed_box"],
            "full_log": log.stat().st_size,
            "matching_excerpt": len(excerpt)
        }, indent=2))


if __name__ == "__main__":
    main()
