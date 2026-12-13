#!/usr/bin/env python3
"""Locate lines in a local UTF-8 file. Check the source before drawing conclusions."""

import argparse
from bisect import bisect_left
from collections import deque
from itertools import chain, zip_longest
import re
import sys

from local_inputs import SourceChanged, ensure_unchanged, local_file, snapshot


GAP = b"...\n"
READ_SIZE = 65536


def escaped_prefix(text, limit):
    """Return bytes and the number of complete source characters they represent."""
    # Windows paths and tab-separated records are common. Escape them in
    # bulk, retaining the character-by-character path for clipped escapes.
    plain = text.replace("\\", "\\\\").replace("\t", "\\t")
    if plain.isprintable():
        data = plain.encode()
        if len(data) <= limit:
            return data, len(text)
        if len(plain) == len(text):
            visible = data[:limit].decode(errors="ignore")
            return visible.encode(), len(visible)
    elif "'" not in text or '"' not in text:
        # repr can quote the entire row without escaping any literal quotes.
        data = repr(text)[1:-1].encode()
        if len(data) <= limit:
            return data, len(text)
    # Keep Unicode line separators, bidi overrides and terminal controls from
    # faking extra lines. Escape literal backslashes too. Never split an escape.
    data = bytearray()
    for index, char in enumerate(text):
        unit = repr(char)[1:-1].encode()
        if len(data) + len(unit) > limit:
            return bytes(data), index
        data.extend(unit)
    return bytes(data), len(text)


def window_bytes(sample, start, length, width, required=0):
    """Show a complete match through required, or decline this window."""
    if required > len(sample):
        return None
    left = b"..." if start else b""
    room = width - len(left)
    if start + len(sample) == length:
        data, used = escaped_prefix(sample, room)
        if used == len(sample):
            return left + data, bool(start)
    data, used = escaped_prefix(sample, room - 3)
    if used < required:
        return None
    return left + data + b"...", True


def rows(source, literals, width, size=None, hit_buffer=None):
    """Scan whole logical lines, retaining a small window even for giant lines."""
    pattern = re.compile("|".join(map(re.escape, literals)), re.IGNORECASE) if literals else None
    lookback = max(map(len, literals)) if literals else 0
    consumed = 0
    while chunk := source.readline(READ_SIZE):
        prefix = overlap = ""
        length = start = end = 0
        target = None
        while chunk:
            # Even a continuously appended file must eventually stop the scan.
            consumed += len(chunk)
            if size is not None and consumed > size:
                raise SourceChanged
            if "\0" in chunk:
                raise ValueError("NUL byte found, expected a UTF-8 text file")
            part = chunk.removesuffix("\n")
            prefix += part[:width - len(prefix)]
            if target is not None:
                target += part[:width - len(target)]
            elif pattern:
                # Keep matches straddling a read boundary, without joining lines.
                window = overlap + part
                match = pattern.search(window)
                if match:
                    offset = length - len(overlap)
                    start, end = offset + match.start(), offset + match.end()
                    target = window[match.start():match.start() + width]
                overlap = window[-lookback:]
            length += len(part)
            if chunk.endswith("\n"):
                break
            chunk = source.readline(READ_SIZE)

        # Keep counting every hit even when there is no more room to display
        # one. Avoid constructing two escaped windows for each hidden match.
        if target is not None and hit_buffer is not None and hit_buffer.size >= hit_buffer.budget:
            yield None, True, None
            continue
        rendered = window_bytes(prefix, 0, length, width, end)
        minimal = None
        if target is not None:
            if rendered is None:
                rendered = window_bytes(target, start, length, width, end - start)
            if rendered is not None:
                # A small budget may only fit the literal and omission marks.
                compact = window_bytes(target[:end - start], start, length, width, end - start)
                if compact and len(compact[0]) < len(rendered[0]):
                    minimal = compact[0]
        yield rendered, target is not None, minimal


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


def preview(source, args, size=None):
    budget = args.max_bytes
    first = Buffer(budget, None if args.match else args.head)
    last = Buffer(budget, None if args.match else args.tail, latest=not args.match)
    before = Buffer(budget, args.context, latest=True)
    total = hits = through = requested = 0
    # Leave room for other lines, including the end of the file.
    for total, (rendered, hit, minimal) in enumerate(rows(source, args.match, budget // 4, size, first), 1):
        if rendered is not None:
            data, clipped = rendered
            label = f"{total}: ".encode()
            short = label + minimal + b"\n" if minimal else None
            row = (total, label + data + b"\n", clipped, hit, short)
        if not args.match:
            first.add(row)
            last.add(row)
        elif hit:
            hits += 1
            # Count the union of all requested windows, even when their rows
            # no longer fit in the buffers. Trim the final window at EOF.
            requested += total + args.context - max(through, total - args.context - 1)
            if rendered is not None:
                first.add(row)
            if before.items:
                for previous in reversed(before.items):
                    last.add(previous)
                before = Buffer(budget, args.context, latest=True)
            through = total + args.context
        elif total <= through:
            last.add(row)
        else:
            before.add(row)

    requested -= max(0, through - total)
    if args.match:
        # Give hits priority over context. Restore file order when printing.
        candidates = chain(first.items, last.items)
    else:
        pairs = zip_longest(first.items, reversed(last.items))
        candidates = chain.from_iterable(pairs)

    def summary(shown, clipped, shown_hits, clipped_hits):
        matches = f" matches={hits}" if args.match else ""
        counts = f"[lines={total}{matches} shown={shown} clipped={clipped}"
        if clipped_hits:
            counts += f" clipped_hits={clipped_hits}"
        if hits > shown_hits:
            counts += f" omitted_hits={hits - shown_hits}"
        if args.match:
            missing = requested - hits - (shown - shown_hits)
            if missing:
                counts += f" omitted_context={missing}"
        return (counts + "]\n").encode()

    chosen = {}
    visible_hits = []
    truncated = clipped_hits = 0
    used = len(GAP) if total else 0
    for row in candidates:
        if not row or row[0] in chosen:
            continue
        number, line, clipped, hit, short = row
        if args.match and not hit:
            # Avoid printing orphaned context for an entirely hidden match.
            index = bisect_left(visible_hits, number - args.context)
            if index == len(visible_hits) or visible_hits[index] > number + args.context:
                continue
        # Inserting a row can split a gap, extend a block or close a gap.
        left_edge = number == 1 or number - 1 in chosen
        right_edge = number == total or number + 1 in chosen
        gap_delta = 1 - left_edge - right_edge
        for candidate, cut in ((line, clipped), (short, True)):
            if not candidate:
                continue
            cost = len(candidate) + gap_delta * len(GAP)
            header = summary(len(chosen) + 1, truncated + cut, len(visible_hits) + hit,
                             clipped_hits + (cut and hit))
            if used + cost + len(header) <= budget:
                chosen[number] = candidate
                if hit:
                    visible_hits.append(number)
                    clipped_hits += cut
                truncated += cut
                used += cost
                break

    result = bytearray(summary(len(chosen), truncated, len(visible_hits), clipped_hits))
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
        epilog="Dots mark omissions. Backslashes and nonprintable characters are escaped. "
               "Each line body gets up to a quarter of the budget. Matches count lines, "
               "not occurrences. Clipped hits may hide other terms on the same line. "
               "Read the source for omitted matches, context or clipped text. "
               "Exit 1 means use a stable source. Exit 2 means invalid input.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("path", help="local UTF-8 text file")
    parser.add_argument("--match", metavar="LITERAL", action="append", help="case-insensitive literal, repeat for OR")
    parser.add_argument("--context", type=int, default=2, help="lines on either side of each matching line")
    parser.add_argument("--max-bytes", type=int, default=8192, help="UTF-8 output limit including summary (minimum 128)")
    parser.add_argument("--head", type=int, default=12, help="first lines without --match")
    parser.add_argument("--tail", type=int, default=20, help="last lines without --match")
    args = parser.parse_args()
    if not 128 <= args.max_bytes <= sys.maxsize or min(args.context, args.head, args.tail) < 0:
        parser.error(f"use --max-bytes between 128 and {sys.maxsize} and nonnegative line counts")
    if any(not word or "\n" in word or "\r" in word for word in args.match or []):
        parser.error("--match must be a nonempty single-line literal")
    try:
        path = local_file(args.path)
        before = snapshot([path])
        try:
            with path.open(encoding="utf-8-sig") as source:
                output = preview(source, args, before[0].st_size)
        finally:
            ensure_unchanged([path], before)
    except SourceChanged:
        sys.stdout.buffer.write(b"[use original: source changed during read]\n")
        return 1
    except (OSError, ValueError, RuntimeError):
        parser.exit(2, "excerpt: expected a regular local UTF-8 text file without NUL bytes\n")
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
