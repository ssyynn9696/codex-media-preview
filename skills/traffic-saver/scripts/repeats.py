#!/usr/bin/env python3
"""Group identical consecutive UTF-8 lines only when the full JSON is smaller."""

import argparse
from itertools import groupby
import json
from pathlib import Path
import sys


PREFIX = b'{"complete":true,"runs":['
SUFFIX = b']}\n'
OVER_BUDGET = b'{"complete":false,"use_original":true,"reason":"over_budget"}\n'
NOT_SMALLER = b'{"complete":false,"use_original":true,"reason":"not_smaller"}\n'


def checked(text):
    if "\0" in text:
        raise ValueError("NUL byte found")
    return text


def encode_run(count, line, first=None):
    # JSON escapes C0 controls. Also escape DEL, C1 and invisible format codes.
    quoted = json.dumps(line, ensure_ascii=False)
    if not quoted.isprintable():
        quoted = json.dumps(line)
    label = f"{first}," if first is not None else ""
    return f"[{label}{count},{quoted}]".encode()


def compact(source, budget, numbered=False):
    runs = []
    prefix = b'{"complete":true,"numbered_runs":[' if numbered else PREFIX
    size = len(prefix) + len(SUFFIX)
    first = 1
    original = 0
    lines = iter(lambda: checked(source.readline(budget)), "")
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
        epilog="For complete output repeat each [count, line] in order, including "
               "its original ending. Otherwise read the original file.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("path", help="local UTF-8 text file")
    parser.add_argument("--max-bytes", type=int, default=8192, help="output limit including LF (minimum 128)")
    parser.add_argument("--numbered", action="store_true", help="emit [first line, count, text] with 1-based positions")
    args = parser.parse_args()
    if not 128 <= args.max_bytes <= sys.maxsize:
        parser.error(f"use --max-bytes between 128 and {sys.maxsize}")
    try:
        path = Path(args.path)
        if args.path.replace("\\", "/").startswith("//") or "://" in args.path:
            raise ValueError("expected a local file")
        if path.resolve().as_posix().startswith("//") or not path.is_file():
            raise ValueError("expected a regular file")
        # Keep any BOM and recognize CR, LF and CRLF without translation.
        with path.open(encoding="utf-8", newline="") as source:
            output = compact(source, args.max_bytes, args.numbered)
    except (OSError, ValueError, RuntimeError):
        parser.exit(2, "repeats: expected a regular local UTF-8 text file without NUL bytes\n")
    sys.stdout.buffer.write(output)


if __name__ == "__main__":
    main()
