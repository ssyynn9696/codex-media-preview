"""Optional full-resolution, pixel-verified review copies of plain PNG screenshots."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import zlib
from pathlib import Path

from local_inputs import SourceChanged, ensure_unchanged, local_file, snapshot

try:
    from PIL import Image, ImageChops, features
except ImportError:
    raise SystemExit("Install Pillow or use the original image directly.")


def original(reason: str) -> dict:
    return {"use_original": True, "reason": reason}


def png_layout(path: Path) -> tuple[int, bool]:
    """Read bit depth and flag possible display metadata, even chunks Pillow ignores."""
    invalid = "Incomplete or invalid PNG layout. Inspect the original."
    with path.open("rb") as source:
        header = source.read(33)
        if len(header) != 33 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR":
            raise ValueError(invalid)
        if zlib.crc32(header[12:29]) != int.from_bytes(header[29:33], "big"):
            raise ValueError(invalid)
        depth, color = header[24:26]
        display_metadata = False
        seen_data = False
        while len(head := source.read(8)) == 8:
            size, kind = int.from_bytes(head[:4], "big"), head[4:]
            if kind == b"IEND":
                # The empty IEND has a fixed four-byte CRC. Require EOF after it.
                if not seen_data or size or source.read(5) != b"\xae\x42\x60\x82":
                    raise ValueError(invalid)
                return depth, display_metadata
            if kind == b"IHDR":
                raise ValueError(invalid)
            if kind in (b"acTL", b"fcTL", b"fdAT"):
                raise ValueError("Animation data. Inspect the original sequence.")
            # Some decoders return pixels even with a bad IDAT checksum. Bound
            # memory while checking all chunks, including trailing metadata.
            first = source.read(min(262144, size))
            checksum = zlib.crc32(first, zlib.crc32(kind))
            remaining = size - len(first)
            while remaining:
                piece = source.read(min(262144, remaining))
                if not piece:
                    raise ValueError(invalid)
                checksum = zlib.crc32(piece, checksum)
                remaining -= len(piece)
            if source.read(4) != checksum.to_bytes(4, "big"):
                raise ValueError(invalid)
            if kind == b"IDAT":
                seen_data = True
            elif kind == b"tRNS" and color == 0 and depth < 8:
                # Low-bit grayscale samples can be expanded to 8 bits while the
                # transparency key is still in its original, smaller range.
                raise ValueError("Low-bit grayscale transparency. Inspect the original.")
            elif kind == b"pHYs":
                if size != 9:
                    raise ValueError(invalid)
                display_metadata |= first[:4] != first[4:8]
            elif kind in (b"tEXt", b"iTXt", b"zTXt"):
                # The uncompressed keyword can identify XMP / raw EXIF even
                # when a PNG has no eXIf chunk. Ordinary comments are harmless.
                key = first[:80].partition(b"\0")[0].lower()
                display_metadata |= key.startswith(
                    (b"raw profile type ", b"xml:com.adobe.xmp", b"xmp", b"exif", b"icc")
                )
            elif kind not in (b"PLTE", b"tRNS", b"tIME"):
                # Includes gAMA, cHRM, sRGB, iCCP, cICP and unfamiliar chunks.
                display_metadata = True
    raise ValueError(invalid)


def plain_png(path: Path) -> bool:
    try:
        depth, display_metadata = png_layout(path)
    except ValueError:
        return False
    return depth == 8 and not display_metadata


def make_copy(source: Path, out: Path) -> dict:
    """Use only for pixel review in a viewer that accepts WebP."""
    before = snapshot([source])
    size = before[0].st_size
    if not 32768 <= size <= 64 * 1024 * 1024:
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
    if len(data) > size * 0.9:
        return original("Less than 10% smaller. No copy written.")
    with Image.open(io.BytesIO(data), formats=["WEBP"]) as check:
        if check.size != pixels.size:
            return original("Size mismatch.")
        delta = ImageChops.difference(pixels, check.convert("RGBA"))
        if delta.getbbox(alpha_only=False) is not None:
            return original("Decoded pixels differ.")
    try:
        ensure_unchanged([source], before)
    except SourceChanged as exc:
        return original(str(exc))
    dest = out / ("pixels-" + hashlib.sha256(data).hexdigest()[:24] + ".webp")
    out.mkdir(parents=True, exist_ok=True)
    try:
        with dest.open("xb") as writer:
            writer.write(data)
    except FileExistsError:
        if dest.is_symlink() or not dest.is_file() or dest.stat().st_size != len(data) or dest.read_bytes() != data:
            return original("Output conflict. Choose a different scratch directory.")
    return {"use_original": False, "source_bytes": size, "review_bytes": len(data),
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
    except (OSError, ValueError, RuntimeError, SyntaxError, TypeError, Image.DecompressionBombError):
        result = original("Cannot verify a local review copy. Inspect the original or check the path.")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
