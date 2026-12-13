"""Optional full-resolution, pixel-verified review copies of plain PNG screenshots."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

from measure import local_file

try:
    from PIL import Image, ImageChops, features
except ImportError:
    raise SystemExit("Install Pillow or use the original image directly.")


def original(reason: str) -> dict:
    return {"use_original": True, "reason": reason}


def plain_png(path: Path) -> bool:
    """Exclude animation, profiles, orientation and unfamiliar rendering metadata."""
    with path.open("rb") as source:
        if source.read(8) != b"\x89PNG\r\n\x1a\n":
            return False
        while head := source.read(8):
            size, kind = int.from_bytes(head[:4], "big"), head[4:]
            if kind == b"IEND":
                return True
            if kind not in (b"IHDR", b"PLTE", b"IDAT", b"tRNS", b"pHYs", b"tEXt", b"iTXt", b"zTXt"):
                return False
            if kind == b"IHDR":
                if size != 13 or source.read(9)[-1:] != b"\x08":
                    return False
                size -= 9
            source.seek(size + 4, 1)
    return False


def make_copy(source: Path, out: Path) -> dict:
    """Use only for pixel review in a viewer that accepts WebP."""
    initial = source.stat()
    if not 32768 <= initial.st_size <= 64 * 1024 * 1024:
        return original("Skip small inputs and expensive conversions.")
    if not features.check("webp") or not plain_png(source):
        return original("Requires a plain 8-bit static PNG and lossless WebP support.")
    with Image.open(source, formats=["PNG"]) as image:
        if image.width * image.height > 16_000_000 or max(image.size) > 16383:
            return original("Large input. Inspect the source directly.")
        pixels = image.convert("RGBA")
    pixels.info.clear()
    buffer = io.BytesIO()
    pixels.save(buffer, format="WEBP", lossless=True, exact=True, method=1)
    data = buffer.getvalue()
    if len(data) > initial.st_size * 0.9:
        return original("Less than 10% smaller. No copy written.")
    with Image.open(io.BytesIO(data), formats=["WEBP"]) as check:
        if check.size != pixels.size:
            return original("Size mismatch.")
        delta = ImageChops.difference(pixels, check.convert("RGBA"))
        if delta.getbbox(alpha_only=False) is not None:
            return original("Decoded pixels differ.")
    final = source.stat()
    if (initial.st_size, initial.st_mtime_ns, initial.st_ino) != (final.st_size, final.st_mtime_ns, final.st_ino):
        return original("Source changed during review.")
    dest = out / ("pixels-" + hashlib.sha256(data).hexdigest()[:24] + ".webp")
    out.mkdir(parents=True, exist_ok=True)
    try:
        with dest.open("xb") as writer:
            writer.write(data)
    except FileExistsError:
        if dest.is_symlink() or not dest.is_file() or dest.stat().st_size != len(data) or dest.read_bytes() != data:
            return original("Output conflict. Choose a different scratch directory.")
    return {"use_original": False, "source_bytes": initial.st_size, "review_bytes": len(data),
            "file": str(dest), "size": pixels.size, "verified": "All decoded 8-bit RGBA pixels. Metadata omitted."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--out", type=Path, required=True, help="Private local scratch directory")
    args = parser.parse_args()
    try:
        if args.out.as_posix().startswith("//") or args.out.resolve().as_posix().startswith("//"):
            raise ValueError("Choose a local output directory.")
        result = make_copy(local_file(args.file), args.out)
    except (OSError, ValueError, RuntimeError, SyntaxError, Image.DecompressionBombError):
        result = original("Cannot verify a local review copy. Inspect the original or check the path.")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
