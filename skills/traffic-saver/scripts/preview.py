"""Make local review copies. Coordinates are in displayed, EXIF-oriented pixels."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import sys
from pathlib import Path

from local_inputs import ensure_unchanged, local_file, snapshot
from lossless import REVIEW_ERRORS, png_layout
from measure import duplicate_map

try:
    from PIL import Image, ImageChops, ImageDraw, ImageOps
except ImportError:
    raise SystemExit("Image previews need Pillow. Run python -m pip install Pillow")

MAX_PIXELS = 40_000_000
FORMATS = ("JPEG", "PNG", "WEBP", "BMP", "GIF")
VIDEO = (".mp4", ".mkv", ".mov", ".webm")
MAX_REGIONS = 6
Box = tuple[int, int, int, int]
DISPLAY_WARNING = "Display metadata or color conversion may affect appearance. Check the originals in a suitable viewer."
SIZE_WARNING = "No byte saving over the distinct source files."


def prefer_originals(info: dict, reason: str) -> None:
    info["prefer_originals"] = True
    reasons = info.setdefault("review_reasons", [])
    if reason not in reasons:
        reasons.append(reason)


def read_image(path: Path) -> tuple[Image.Image, bool]:
    """Return oriented pixels and whether conversion could lose display information."""
    with Image.open(path, formats=FORMATS) as source:
        if source.width * source.height > MAX_PIXELS:
            raise ValueError("Over 40 MP. Inspect the original with a suitable local viewer.")
        if getattr(source, "is_animated", False):
            raise ValueError("Animated image. Inspect its sequence in a local animation viewer.")
        if source.mode not in ("1", "L", "LA", "P", "RGB", "RGBA", "RGBX", "CMYK"):
            raise ValueError("Unsupported pixel mode. Use the original for precision review.")
        if source.format == "PNG":
            depth, display_risk = png_layout(path)
            # Pillow can silently decode 16-bit truecolor PNGs to 8 bits.
            if depth > 8:
                raise ValueError("High bit-depth PNG. Use the original for precision review.")
        else:
            source.load()
            density = source.info.get("jfif_density", source.info.get("dpi", (1, 1)))
            display_risk = source.mode == "CMYK" or density[0] != density[1] or any(
                key in source.info for key in ("icc_profile", "exif", "xmp", "gamma", "srgb", "chromaticity")
            )
        return ImageOps.exif_transpose(source), display_risk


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


def overview(args: argparse.Namespace, paths: list[Path], sizes: list[int]) -> dict:
    edge = args.edge
    if not 256 <= edge <= 2048:
        raise ValueError("Choose a preview edge between 256 and 2048.")
    tiles = []
    info = {"review": "overview only", "lossy": True, "source_bytes": sum(sizes)}
    unique_bytes = info["source_bytes"]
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
        info["limitations"] = ("Sparse JPEG samples for navigation only. Timing is approximate. "
                               "Check continuous footage, audio and other video streams separately.")
    else:
        if len(paths) > 12:
            raise ValueError("Split the inputs into batches of up to 12 images.")
        duplicates = duplicate_map(paths, sizes)
        for i, path in enumerate(paths, 1):
            if i in duplicates:
                continue
            image, display_risk = read_image(path)
            if display_risk:
                prefer_originals(info, DISPLAY_WARNING)
            tiles.append((f"#{i}", thumbnail(image, edge)))
            image.close()
        info["duplicate_of"] = duplicates
        if duplicates:
            unique_bytes = sum(size for i, size in enumerate(sizes, 1) if i not in duplicates)
            info["unique_source_bytes"] = unique_bytes
        info["limitations"] = ("JPEG on gray can hide small changes, transparency and color differences. "
                               "Matching previews do not establish matching originals.")
    info["preview"] = save_review(contact_sheet(tiles, edge), args.out, detail=False)
    info["review_bytes"] = info["preview"]["bytes"]
    if info["review_bytes"] >= unique_bytes:
        prefer_originals(info, SIZE_WARNING)
    return info


def padded(box: Box, size: tuple[int, int], pad: int) -> Box:
    x, y, right, bottom = box
    w, h = size
    return max(0, x-pad), max(0, y-pad), min(w, right+pad), min(h, bottom+pad)


def merge_group(groups: list[Box], box: Box, gap: int) -> None:
    """Merge touching regions, rechecking earlier ones as the box grows."""
    x1, y1, x2, y2 = box
    i = 0
    while i < len(groups):
        left, top, right, bottom = groups[i]
        if x1 > right+gap or left > x2+gap or y1 > bottom+gap or top > y2+gap:
            i += 1
            continue
        x1, y1 = min(x1, left), min(y1, top)
        x2, y2 = max(x2, right), max(y2, bottom)
        groups.pop(i)
        i = 0
    groups.append((x1, y1, x2, y2))


def find_regions(delta: Image.Image, bounds: Box, pad: int) -> tuple[list[Box], str | None]:
    """Group exact changes whose padded boxes touch. Never truncate the result."""
    x, y, right, bottom = bounds
    # At most 64 x 64 tiles, including on long, narrow images. Tiles partition
    # the work only. Every pixel in each tile participates at full precision.
    step = max(32, math.ceil(max(right-x, bottom-y) / 64))
    groups: list[Box] = []
    for top in range(y, bottom, step):
        for left in range(x, right, step):
            tile = (left, top, min(left+step, right), min(top+step, bottom))
            change = delta.crop(tile).getbbox(alpha_only=False)
            if change is None:
                continue
            x1, y1, x2, y2 = change
            box = (left+x1, top+y1, left+x2, top+y2)
            merge_group(groups, box, gap=2*pad)
            if len(groups) > MAX_REGIONS:
                return [bounds], f"More than {MAX_REGIONS} separate groups during the scan."

    def area(box: Box) -> int:
        x1, y1, x2, y2 = padded(box, delta.size, pad)
        return (x2-x1) * (y2-y1)

    if len(groups) < 2:
        return [bounds], "Only one group after padding."
    # Only split for a substantial reduction in reviewed pixels. Encoded
    # bytes depend on image content and the PNG encoder.
    if 2 * sum(map(area, groups)) > area(bounds):
        return [bounds], "Splitting would reduce the padded area by less than half."
    return sorted(groups, key=lambda box: (box[1], box[0])), None


def details(args: argparse.Namespace, paths: list[Path], sizes: list[int]) -> dict:
    info = {"review": "oriented 8-bit RGBA pixels only", "source_bytes": sum(sizes), "review_bytes": 0}
    images = []
    for path in paths:
        image, display_risk = read_image(path)
        if display_risk:
            prefer_originals(info, DISPLAY_WARNING)
        images.append(detail_pixels(image))
        image.close()
    w, h = images[0].size
    info["source_size"] = (w, h)

    def render(crop: Box) -> dict:
        crops = []
        for im in images:
            tile = im.crop(crop)
            # Compare in RGBA first. Only an entirely opaque *crop* can omit
            # its constant alpha plane without changing any decoded pixel.
            if args.compact and tile.getchannel("A").getextrema() == (255, 255):
                tile = tile.convert("RGB")
            item = save_review(tile, args.out, detail=True)
            if args.compact:
                item["mode"] = tile.mode
            crops.append(item)
        info["review_bytes"] += sum(c["bytes"] for c in crops)
        return {"crop_box": crop, "crops": crops}

    if args.mode == "diff":
        if images[1].size != (w, h):
            raise ValueError("Dimensions differ. Review the full layouts separately.")
        if args.pad < 0:
            raise ValueError("Padding must be nonnegative.")
        # All four bands matter, including RGB changes with unchanged alpha.
        delta = ImageChops.difference(*images)
        bounds = delta.getbbox(alpha_only=False)
        info["changed_box"] = bounds
        if bounds is None:
            if args.regions:
                info.update(strategy="inspect_originals" if info.get("prefer_originals") else "unchanged", regions=[])
            info["note"] = "No decoded pixel change. Metadata, color profiles and behavior were not compared."
            return info
        if args.regions:
            groups, reason = find_regions(delta, bounds, args.pad)
            delta.close()
            if (args.skip_full_frame and len(groups) == 1
                    and padded(groups[0], (w, h), args.pad) == (0, 0, w, h)):
                prefer_originals(info, "The pair would cover both full images. Skipped encoding.")
                info.update(strategy="inspect_originals", regions=[])
                return info
            info["strategy"] = "single" if reason else "regions"
            if reason:
                info["fallback_reason"] = reason
            info["regions"] = [
                {"changed_box": group, **render(padded(group, (w, h), args.pad))}
                for group in groups
            ]
        else:
            delta.close()
            info.update(render(padded(bounds, (w, h), args.pad)))
    else:
        x, y, width, height = args.box
        if min(width, height) <= 0 or min(x, y) < 0 or x+width > w or y+height > h:
            raise ValueError("Crop must be positive and inside the displayed image.")
        info.update(render((x, y, x+width, y+height)))
    if info["review_bytes"] >= info["source_bytes"]:
        prefer_originals(info, SIZE_WARNING)
    info["note"] = ("Use originals for context and color. PNG crops omit profiles and metadata. "
                    "RGB changes under zero alpha may be invisible.")
    if args.mode == "diff":
        info["note"] += " Increase --pad if labels are cut off."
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
    diff.add_argument("--pad", type=int, default=96, help="Context in pixels on each side (default 96)")
    diff.add_argument("--regions", action="store_true",
                      help=f"Use up to {MAX_REGIONS} before/after pairs if this at least halves the padded area")
    diff.add_argument("--skip-full-frame", action="store_true",
                      help="Use --regions and skip writing copies if the final pair covers both full images")
    for sub in (crop, diff):
        sub.add_argument("--compact", action="store_true",
                         help="Allow RGB PNG for fully opaque crops only. Keep translucent pixels in RGBA.")
    for sub in (images, video, crop, diff):
        sub.add_argument("--out", type=Path, required=True, help="Local scratch directory")
    for sub, default in ((images, 1024), (video, 1440)):
        sub.add_argument("--edge", type=int, default=default)
    args = parser.parse_args()
    if args.mode == "diff" and args.skip_full_frame:
        args.regions = True
    try:
        if str(args.out).startswith(("//", "\\\\")) or args.out.resolve().as_posix().startswith("//"):
            raise ValueError("Choose a local output directory.")
        paths = [local_file(p) for p in args.files]
        before = snapshot(paths)
        work = overview if args.mode in ("images", "video") else details
        result = work(args, paths, [item.st_size for item in before])
        ensure_unchanged(paths, before)
        print(json.dumps(result))
        return 0
    except REVIEW_ERRORS as exc:
        print(f"Cannot prepare preview: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
