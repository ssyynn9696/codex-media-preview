#!/usr/bin/env python3
"""Group identical consecutive UTF-8 lines only when the full JSON is smaller."""

import argparse
from itertools import groupby
import json
import sys

from local_inputs import SourceChanged, ensure_unchanged, local_file, snapshot


PREFIX = b'{"complete":true,"runs":['
SUFFIX = b']}\n'
OVER_BUDGET = b'{"complete":false,"use_original":true,"reason":"over_budget"}\n'
NOT_SMALLER = b'{"complete":false,"use_original":true,"reason":"not_smaller"}\n'
SOURCE_CHANGED = b'{"complete":false,"use_original":true,"reason":"source_changed"}\n'


def encode_run(count, line, first=None):
    # JSON escapes C0 controls. Also escape DEL, C1 and invisible format codes.
    quoted = json.dumps(line, ensure_ascii=False)
    if not quoted.isprintable():
        quoted = json.dumps(line)
    label = f"{first}," if first is not None else ""
    return f"[{label}{count},{quoted}]".encode()


def compact(source, budget, numbered=False, size_limit=None):
    # A UTF-8 byte count bounds the character count. Also check while draining
    # an oversized file or grouping one endlessly appended run of equal lines.
    consumed = 0

    def checked(data):
        nonlocal consumed
        consumed += len(data)
        if size_limit is not None and consumed > size_limit:
            raise SourceChanged
        if "\0" in data:
            raise ValueError("NUL byte found")
        return data

    runs = []
    prefix = b'{"complete":true,"numbered_runs":[' if numbered else PREFIX
    size = len(prefix) + len(SUFFIX)
    first = 1
    original = 0
    limit = budget if size_limit is None else min(budget, size_limit + 1)
    lines = iter(lambda: checked(source.readline(limit)), "")
    for line, group in groupby(lines):
        # A read at the limit could be a fragment. Even one copy cannot fit.
        if len(line) == budget:
            break
        count = sum(1 for _ in group)
        original += count * len(line.encode())
        run = encode_run(count, line, first if numbered else None)
        first += count
        size += len(run) + bool(runs)  # comma between runs
        if size > budget:
            break
        runs.append(run)
    else:
        if size_limit is not None and original != size_limit:
            raise SourceChanged
        if size >= original:
            return NOT_SMALLER
        return prefix + b",".join(runs) + SUFFIX

    # Still reject invalid UTF-8 or NUL anywhere in an oversized file.
    while checked(source.read(65536)):
        pass
    return OVER_BUDGET


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Check complete even on exit 0. For complete output repeat each "
               "[count, line] in order, including its original ending. Otherwise "
               "read the original. Exit 1 means the input changed. Exit 2 means invalid input.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("path", help="local UTF-8 text file")
    parser.add_argument("--max-bytes", type=int, default=8192, help="output limit including LF (minimum 128)")
    parser.add_argument("--numbered", action="store_true", help="emit [first line, count, text] with 1-based positions")
    args = parser.parse_args()
    if not 128 <= args.max_bytes <= sys.maxsize:
        parser.error(f"use --max-bytes between 128 and {sys.maxsize}")
    try:
        path = local_file(args.path)
        before = snapshot([path])
        # Keep any BOM and recognize CR, LF and CRLF without translation.
        try:
            with path.open(encoding="utf-8", newline="") as source:
                output = compact(source, args.max_bytes, args.numbered, before[0].st_size)
        finally:
            ensure_unchanged([path], before)
    except SourceChanged:
        sys.stdout.buffer.write(SOURCE_CHANGED)
        return 1
    except (OSError, ValueError, RuntimeError):
        parser.exit(2, "repeats: expected a regular local UTF-8 text file without NUL bytes\n")
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
