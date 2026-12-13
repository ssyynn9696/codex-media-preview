#!/usr/bin/env python3
"""Print a byte-bounded preview of a local UTF-8 log, diff or source file."""

import argparse
from collections import deque
from itertools import chain, zip_longest
from pathlib import Path
import re
import sys


GAP = b"...\n"
READ_SIZE = 65536
CONTROLS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def rows(source, literals, width):
    """Scan whole logical lines, retaining a small window even for giant lines."""
    pattern = re.compile("|".join(map(re.escape, literals)), re.IGNORECASE) if literals else None
    lookback = max(map(len, literals)) if literals else 0
    while chunk := source.readline(READ_SIZE):
        sample = overlap = ""
        length = start = 0
        hit = False
        while chunk:
            if "\0" in chunk:
                raise ValueError("NUL byte found, expected a UTF-8 text file")
            part = chunk.removesuffix("\n")
            sample += part[:width - len(sample)]
            if pattern and not hit:
                # Keep matches straddling a read boundary, without joining lines.
                window = overlap + part
                match = pattern.search(window)
                if match:
                    hit = True
                    offset = length - len(overlap)
                    end = offset + match.end()
                    complete = len(chunk) < READ_SIZE or chunk.endswith("\n")
                    fits = complete and length + len(part) <= width and len(sample.encode()) <= width
                    if not fits and (end > width or len(sample[:end].encode()) > width - 3):
                        start = offset + match.start()
                        sample = window[match.start():match.start() + width]
                overlap = window[-lookback:]
            length += len(part)
            if chunk.endswith("\n"):
                break
            chunk = source.readline(READ_SIZE)

        data = (b"..." if start else b"") + CONTROLS.sub("?", sample).encode()
        clipped = start + len(sample) < length or len(data) > width
        if clipped:
            data = data[:width - 3].decode(errors="ignore").encode() + b"..."
        yield data, hit, bool(start or clipped)


class Buffer:
    """Bound stored rows by both count and bytes, keeping oldest or newest."""

    def __init__(self, budget, count=None, latest=False):
        self.items = deque()
        self.budget = budget
        self.count = count
        self.latest = latest
        self.size = 0

    def add(self, row):
        if self.count == 0:
            return
        while self.size >= self.budget or len(self.items) == self.count:
            if not self.latest:
                return
            self.size -= len(self.items.popleft()[1])
        self.items.append(row)
        self.size += len(row[1])


def preview(source, args):
    budget = args.max_bytes
    first = Buffer(budget, None if args.match else args.head)
    last = Buffer(budget, None if args.match else args.tail, latest=not args.match)
    before = Buffer(budget, args.context, latest=True)
    total = hits = through = 0
    hit_numbers = set()
    # Leave room for other lines, including the end of the file.
    for total, (data, hit, clipped) in enumerate(rows(source, args.match, budget // 4), 1):
        row = (total, f"{total}: ".encode() + data + b"\n", clipped)
        if not args.match:
            first.add(row)
            last.add(row)
        elif hit:
            hits += 1
            first.add(row)
            if first.items and first.items[-1][0] == total:
                hit_numbers.add(total)
            for previous in reversed(before.items):
                last.add(previous)
            before = Buffer(budget, args.context, latest=True)
            through = total + args.context
        elif total <= through:
            last.add(row)
        else:
            before.add(row)

    if args.match:
        # Give hits priority over context. Restore file order when printing.
        candidates = chain(first.items, last.items)
    else:
        pairs = zip_longest(first.items, reversed(last.items))
        candidates = chain.from_iterable(pairs)

    def summary(shown, clipped, omitted):
        matches = f" matches={hits}" if args.match else ""
        missing = f" omitted_hits={omitted}" if omitted else ""
        return f"[lines={total}{matches} shown={shown} clipped={clipped}{missing}]\n".encode()

    chosen = {}
    truncated = 0
    left = budget - len(summary(total, total, hits)) - (len(GAP) if total else 0)
    for row in candidates:
        if not row or row[0] in chosen:
            continue
        number, line, clipped = row
        # Inserting a row can split a gap, extend a block or close a gap.
        left_edge = number == 1 or number - 1 in chosen
        right_edge = number == total or number + 1 in chosen
        gap_delta = 1 - left_edge - right_edge
        cost = len(line) + gap_delta * len(GAP)
        if cost <= left:
            chosen[number] = line
            truncated += clipped
            left -= cost

    missing = hits - sum(n in hit_numbers for n in chosen)
    result = bytearray(summary(len(chosen), truncated, missing))
    previous = 0
    for number in sorted(chosen):
        if previous + 1 < number:
            result.extend(GAP)
        result.extend(chosen[number])
        previous = number
    if previous < total:
        result.extend(GAP)
    return result


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Each line body gets up to a quarter of the budget. "
               "Dots mark omissions. The clipped count covers shortened lines shown.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("path", type=Path)
    parser.add_argument("--match", metavar="LITERAL", action="append", help="case-insensitive literal, repeat for OR")
    parser.add_argument("--context", type=int, default=2, help="lines on either side of each matching line")
    parser.add_argument("--max-bytes", type=int, default=8192, help="UTF-8 output limit including summary (minimum 128)")
    parser.add_argument("--head", type=int, default=12, help="first lines without --match")
    parser.add_argument("--tail", type=int, default=20, help="last lines without --match")
    args = parser.parse_args()
    if args.max_bytes < 128 or min(args.context, args.head, args.tail) < 0:
        parser.error("use --max-bytes >= 128 and nonnegative line counts")
    if any(not word or "\n" in word or "\r" in word for word in args.match or []):
        parser.error("--match must be a nonempty single-line literal")
    try:
        if args.path.as_posix().startswith("//") or args.path.resolve().as_posix().startswith("//") or not args.path.is_file():
            raise ValueError("expected a regular input file")
        with args.path.open(encoding="utf-8-sig") as source:
            output = preview(source, args)
    except UnicodeDecodeError:
        parser.exit(2, "excerpt: expected a UTF-8 text file\n")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"excerpt: {exc}\n")
    sys.stdout.buffer.write(output)


if __name__ == "__main__":
    main()
