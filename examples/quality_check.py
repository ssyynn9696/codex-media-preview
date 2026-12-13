"""Synthetic review fixtures. Measure local bytes and wall time, including CLI startup."""
import ast
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageDraw


TOOLS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"


def run(tool, *args):
    start = time.perf_counter()
    output = subprocess.check_output([sys.executable, "-B", str(TOOLS / tool), *map(str, args)])
    return output, round(1000 * (time.perf_counter() - start), 1)


def compare_images(directory):
    before, after = directory / "before.png", directory / "after.png"
    canvas = Image.new("RGBA", (2400, 1440), "#f8fafc")
    draw = ImageDraw.Draw(canvas)
    for i in range(96):
        x, y = 16 + 198 * (i % 12), 16 + 176 * (i // 12)
        draw.rounded_rectangle((x, y, x+180, y+151), 9, fill="#dae7ee")
        draw.text((x+14, y+25), f"Record {i+1}", fill="#233754", font_size=17)
    canvas.save(before)
    restored = canvas.copy()
    draw.rectangle((37, 91, 145, 110), fill="#2f5b42")
    canvas.putpixel((2242, 1324), (1, 2, 3, 0))
    canvas.save(after)

    original, single_ms = run("preview.py", "diff", before, after, "--out", directory)
    paired, region_ms = run("preview.py", "diff", before, after, "--regions", "--out", directory)
    old_size = sum(item["bytes"] for item in json.loads(original)["crops"])
    new_size = 0
    for region in json.loads(paired)["regions"]:
        new_size += sum(item["bytes"] for item in region["crops"])
        with Image.open(region["crops"][1]["file"]) as patch:
            restored.paste(patch, tuple(region["crop_box"]))
    if restored.tobytes() != canvas.tobytes():
        raise ValueError("Region replay failed")

    raw, ms = run("lossless.py", after, "--out", directory)
    report = json.loads(raw)
    if not report["use_original"]:
        with Image.open(report["file"]) as copy:
            if copy.convert("RGBA").tobytes() != canvas.tobytes():
                raise ValueError("Full-frame replay failed")
    return {
        "single_area": {"bytes": old_size, "ms": single_ms},
        "separate_regions": {"bytes": new_size, "ms": region_ms, "replayed": True},
        "full_frame": {"source_bytes": after.stat().st_size, "ms": ms,
                       "review_bytes": report.get("review_bytes"), "use_original": report["use_original"]},
    }


def compare_text(directory):
    log = directory / "example.log"
    log.write_bytes(b"ready\r\n" * 12000 + b"warning: delayed\n" + b"ready\r\n" * 8000 + b"done")
    folded, log_ms = run("repeats.py", log)
    replay = "".join(line * count for count, line in json.loads(folded)["runs"])
    if replay.encode() != log.read_bytes():
        raise ValueError("Line replay failed")

    before, after = directory / "before.txt", directory / "after.txt"
    lines = [f"item_{n:05} = 'unchanged'\n" for n in range(4000)]
    before.write_bytes("".join(lines).encode())
    for n in (75, 3024):
        lines[n] = f"item_{n:05} = '修订版'\r\n"
    after.write_bytes("".join(lines).encode())
    delta, change_ms = run("changes.py", before, after)
    updated = before.read_bytes().splitlines(keepends=True)
    blocks = re.split(r"^@@ -(\d+),(\d+) \+\d+,\d+ @@\n", delta.decode(), flags=re.M)
    for index in reversed(range(1, len(blocks), 3)):
        first, removed, body = blocks[index:index+3]
        start = int(first) - (int(removed) > 0)
        changed = [ast.literal_eval(row[1:]).encode() for row in body.splitlines() if row[0] != "-"]
        updated[start:start+int(removed)] = changed
    if b"".join(updated) != after.read_bytes():
        raise ValueError("Text replay failed")
    return {
        "log": {"source_bytes": log.stat().st_size, "output_bytes": len(folded),
                "ms": log_ms, "replayed": True},
        "text_revision": {"source_bytes": after.stat().st_size, "output_bytes": len(delta),
                          "ms": change_ms, "replayed": True}
    }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        print(json.dumps({**compare_images(folder), **compare_text(folder)}, indent=2))
