"""Make local review copies. Coordinates are in displayed, EXIF-oriented pixels."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import sys
from pathlib import Path

from measure import file_hash, local_file

try:
    from PIL import Image, ImageChops, ImageDraw, ImageOps
except ImportError:
    raise SystemExit("Image previews need Pillow. Run python -m pip install Pillow")

MAX_PIXELS = 40_000_000
FORMATS = ("JPEG", "PNG", "WEBP", "BMP", "GIF")
VIDEO = (".mp4", ".mkv", ".mov", ".webm")


def read_image(path: Path) -> Image.Image:
    with Image.open(path, formats=FORMATS) as source:
        if source.width * source.height > MAX_PIXELS:
            raise ValueError("Over 40 MP. Inspect the original with a suitable local viewer.")
        if getattr(source, "is_animated", False):
            raise ValueError("Animated image. Inspect its sequence in a local animation viewer.")
        if source.mode not in ("1", "L", "LA", "P", "RGB", "RGBA", "RGBX", "CMYK"):
            raise ValueError("Unsupported pixel mode. Use the original for precision review.")
        # Pillow can silently decode 16-bit truecolor PNGs to 8 bits.
        if source.format == "PNG":
            with path.open("rb") as stream:
                if stream.read(25)[24] > 8:
                    raise ValueError("High bit-depth PNG. Use the original for precision review.")
        source.load()
        return ImageOps.exif_transpose(source)


def detail_pixels(image: Image.Image) -> Image.Image:
    if image.mode == "CMYK":
        raise ValueError("Use a color-managed viewer for CMYK detail review.")
    result = image.convert("RGBA")
    result.info.clear()
    return result


def thumbnail(image: Image.Image, edge: int) -> Image.Image:
    rgba = image.convert("RGBA")
    rgba.thumbnail((edge, edge), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", rgba.size, "#ededed")
    canvas.paste(rgba, mask=rgba.getchannel("A"))
    return canvas


def contact_sheet(tiles: list[tuple[str, Image.Image]], edge: int) -> Image.Image:
    if len(tiles) == 1:
        return tiles[0][1]
    cols = math.ceil(math.sqrt(len(tiles)))
    rows = math.ceil(len(tiles) / cols)
    side = (edge - 8) // cols
    width = min(side, max(im.width for _, im in tiles) + 8)
    width = max(min(side, 90), width)
    height = min((edge - 8) // rows, max(im.height for _, im in tiles) + 28)
    sheet = Image.new("RGB", (width * cols + 8, height * rows + 8), "#1d222c")
    draw = ImageDraw.Draw(sheet)
    for i, (label, im) in enumerate(tiles):
        im.thumbnail((width - 8, height - 26), Image.Resampling.LANCZOS)
        x = 4 + (i % cols) * width
        y = 4 + (i // cols) * height
        sheet.paste(im, (x + (width - im.width) // 2, y + (height - 22 - im.height) // 2))
        draw.text((x + 4, y + height - 19), label, fill="white")
    return sheet


def save_review(image: Image.Image, out: Path, *, detail: bool) -> dict:
    buffer = io.BytesIO()
    if detail:
        image.save(buffer, format="PNG")
        suffix = "png"
    else:
        image.save(buffer, format="JPEG", quality=84, optimize=True)
        suffix = "jpg"
    data = buffer.getvalue()
    name = "review-" + hashlib.sha256(data).hexdigest()[:24] + "." + suffix
    out.mkdir(parents=True, exist_ok=True)
    path = out / name
    try:
        with path.open("xb") as f:
            f.write(data)
        reused = False
    except FileExistsError:
        if path.is_symlink() or not path.is_file() or path.stat().st_size != len(data) or path.read_bytes() != data:
            raise ValueError("Output conflict. Use a different scratch directory.") from None
        reused = True
    return {"file": str(path), "bytes": len(data), "size": image.size, "reused": reused}


def overview(args: argparse.Namespace, paths: list[Path]) -> dict:
    edge = args.edge
    if not 256 <= edge <= 2048:
        raise ValueError("Choose a preview edge between 256 and 2048.")
    tiles = []
    info = {"review": "overview only", "source_bytes": sum(p.stat().st_size for p in paths)}
    if args.mode == "video":
        from video_frames import sample_video

        if paths[0].suffix.lower() not in VIDEO:
            raise ValueError("Expected .mp4, .mov, .mkv or .webm.")
        if not 1 <= args.frames <= 12:
            raise ValueError("Choose 1 to 12 samples per sheet.")
        sample_edge = min(edge, 2 * edge // math.ceil(math.sqrt(args.frames)))
        frames = sample_video(paths[0], args.frames, sample_edge)
        info["requested_seconds"] = [round(t, 4) for t, _ in frames]
        tiles = [(f"#{i}", thumbnail(img, sample_edge)) for i, (_, img) in enumerate(frames, 1)]
        info["limitations"] = "Sparse visual samples only. Check motion and audio separately."
    else:
        if len(paths) > 12:
            raise ValueError("Split the inputs into batches of up to 12 images.")
        seen = {}
        duplicates = {}
        for i, path in enumerate(paths, 1):
            digest = file_hash(path)
            if digest in seen:
                duplicates[i] = seen[digest]
                continue
            seen[digest] = i
            image = read_image(path)
            tiles.append((f"#{i}", thumbnail(image, edge)))
            image.close()
        info["duplicate_of"] = duplicates
        info["limitations"] = "Lossy overview on gray. Check fine detail and color on originals."
    info["preview"] = save_review(contact_sheet(tiles, edge), args.out, detail=False)
    return info


def details(args: argparse.Namespace, paths: list[Path]) -> dict:
    images = [detail_pixels(read_image(p)) for p in paths]
    w, h = images[0].size
    info = {"review": "oriented 8-bit RGBA pixels only", "source_size": (w, h)}
    if args.mode == "diff":
        if images[1].size != (w, h):
            raise ValueError("Dimensions differ. Review the full layouts separately.")
        if args.pad < 0:
            raise ValueError("Padding must be nonnegative.")
        # All four bands matter, including RGB changes with unchanged alpha.
        bounds = ImageChops.difference(*images).getbbox(alpha_only=False)
        info["changed_box"] = bounds
        if bounds is None:
            info["note"] = "No decoded pixel change. Metadata, color profiles and behavior were not compared."
            return info
        x, y, right, bottom = bounds
        pad = args.pad
        box = (max(0, x-pad), max(0, y-pad), min(w, right+pad), min(h, bottom+pad))
    else:
        x, y, width, height = args.box
        if min(width, height) <= 0 or min(x, y) < 0 or x+width > w or y+height > h:
            raise ValueError("Crop must be positive and inside the displayed image.")
        box = (x, y, x+width, y+height)
    info["crop_box"] = box
    info["crops"] = [save_review(im.crop(box), args.out, detail=True) for im in images]
    info["note"] = "If labels or layout are cut off, expand --pad or check the original. PNG crops omit profiles and metadata. Use originals for color-critical checks."
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    images = modes.add_parser("images", help="One image or a numbered contact sheet")
    images.add_argument("files", nargs="+")
    video = modes.add_parser("video", help="Uniformly sampled, numbered frames")
    video.add_argument("files", nargs=1)
    video.add_argument("--frames", type=int, default=6)
    crop = modes.add_parser("crop", help="Native-size PNG region")
    crop.add_argument("files", nargs=1)
    crop.add_argument("--box", type=int, nargs=4, metavar=("X","Y","WIDTH","HEIGHT"), required=True)
    diff = modes.add_parser("diff", help="Pixel changes in equally sized screenshots")
    diff.add_argument("files", nargs=2, metavar="IMAGE")
    diff.add_argument("--pad", type=int, default=96)
    for sub in (images, video, crop, diff):
        sub.add_argument("--out", type=Path, required=True, help="Local scratch directory")
    for sub, default in ((images, 1024), (video, 1440)):
        sub.add_argument("--edge", type=int, default=default)
    args = parser.parse_args()
    try:
        if str(args.out).startswith(("//", "\\\\")) or args.out.resolve().as_posix().startswith("//"):
            raise ValueError("Choose a local output directory.")
        paths = [local_file(p) for p in args.files]
        work = overview if args.mode in ("images", "video") else details
        print(json.dumps(work(args, paths)))
        return 0
    except (ValueError, OSError, Image.DecompressionBombError, SyntaxError, RuntimeError) as exc:
        print(f"Cannot prepare preview: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
