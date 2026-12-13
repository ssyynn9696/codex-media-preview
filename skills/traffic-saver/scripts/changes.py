#!/usr/bin/env python3
"""Show complete UTF-8 changes only when BEFORE has already been reviewed."""

import argparse
from difflib import SequenceMatcher
from pathlib import Path
import re
import sys


MAX_INPUT = 2 * 1024 * 1024
MAX_LINES = 100_000
CHECK = b"[changes] Use only with a reviewed BEFORE. Read originals for wider context.\n"


class UseOriginals(Exception):
    """Skip the entire preview when a safe, smaller comparison is unavailable."""


def local_file(name):
    if name.startswith(("//", "\\\\")) or "://" in name:
        raise ValueError
    path = Path(name)
    if path.as_posix().startswith("//") or path.resolve().as_posix().startswith("//") or not path.is_file():
        raise ValueError
    return path


def signature(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def read_lines(path):
    with path.open("rb") as source:
        raw = source.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise UseOriginals("input exceeds 2 MiB")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise UseOriginals("expected UTF-8 text") from None
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", text):
        raise UseOriginals("binary or control characters")
    # Count CR, LF and CRLF without allocating millions of tiny lines.
    endings = raw.count(b"\r") + raw.count(b"\n") - raw.count(b"\r\n")
    if endings + int(bool(raw) and not raw.endswith((b"\n", b"\r"))) > MAX_LINES:
        raise UseOriginals("input exceeds 100000 lines")
    return raw.splitlines(keepends=True), len(raw)


class BoundedMatcher(SequenceMatcher):
    # Reserve work for every candidate position, including recursive searches
    # of smaller regions. Repeated lines can otherwise cost quadratic time.
    remaining = 2_000_000

    def find_longest_match(self, alo=0, ahi=None, blo=0, bhi=None):
        if ahi is None:
            ahi = len(self.a)
        for i in range(alo, ahi):
            self.remaining -= 1 + len(self.b2j.get(self.a[i], ()))
            if self.remaining < 0:
                raise UseOriginals("comparison too expensive")
        return super().find_longest_match(alo, ahi, blo, bhi)


def hunks(before, after, context):
    # Skip long identical ends in linear time, preserving the requested context.
    common = min(len(before), len(after))
    start = end = 0
    while start < common and before[start] == after[start]:
        start += 1
    while start + end < common and before[-end - 1] == after[-end - 1]:
        end += 1
    start = max(0, start - context)
    end = max(0, end - context)
    a, b = before[start:len(before) - end], after[start:len(after) - end]
    matcher = BoundedMatcher(None, a, b, autojunk=False)

    def span(first, last):
        # An empty side identifies the line just before the change.
        return f"{start + first + (last > first)},{last - first}"

    for group in matcher.get_grouped_opcodes(context):
        old = span(group[0][1], group[-1][2])
        new = span(group[0][3], group[-1][4])
        yield f"@@ -{old} +{new} @@\n"
        for tag, i, j, k, l in group:
            for line in a[i:j]:
                yield (" " if tag == "equal" else "-") + repr(line.decode()) + "\n"
            if tag != "equal":
                for line in b[k:l]:
                    yield "+" + repr(line.decode()) + "\n"


def compare(before, after, context, budget):
    if before.samefile(after):
        raise UseOriginals("select two distinct snapshots")
    initial = signature(before), signature(after)
    a, _ = read_lines(before)
    b, size = read_lines(after)
    if initial != (signature(before), signature(after)):
        raise UseOriginals("input changed during comparison")
    if a == b:
        return b"[identical]\n"
    result = bytearray(CHECK)
    for row in hunks(a, b, context):
        result.extend(row.encode())
        if len(result) > budget:
            raise UseOriginals("complete changes exceed byte budget")
        if len(result) >= size:
            raise UseOriginals("changes would not be smaller than AFTER")
    return result


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Quoted lines preserve whitespace and endings. Exit 1 means read originals.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("before", metavar="BEFORE")
    parser.add_argument("after", metavar="AFTER")
    parser.add_argument("--context", type=int, default=3, help="lines around each change")
    parser.add_argument("--max-bytes", type=int, default=8192, help="total UTF-8 bytes (minimum 128)")
    args = parser.parse_args()
    if args.context < 0 or args.max_bytes < 128:
        parser.error("use nonnegative --context and --max-bytes >= 128")
    try:
        result = compare(local_file(args.before), local_file(args.after), args.context, args.max_bytes)
    except UseOriginals as reason:
        sys.stdout.buffer.write(f"[use originals: {reason}]\n".encode())
        return 1
    except (OSError, ValueError, RuntimeError):
        parser.exit(2, "changes: choose readable regular local files or inspect originals directly.\n")
    sys.stdout.buffer.write(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
