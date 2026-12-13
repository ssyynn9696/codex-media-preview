"""Check selected local inputs for changes while a review is running.

This is a metadata check, not a lock or a replacement for versioned source files.
"""
from __future__ import annotations

import os
import stat
from collections.abc import Sequence
from pathlib import Path


class SourceChanged(ValueError):
    """Input identity, size or timestamps changed during the operation."""


def local_file(name: str) -> Path:
    if name.replace("\\", "/").startswith("//") or "://" in name:
        raise ValueError("Choose a local file, not a URL or network share.")
    path = Path(name)
    if path.resolve().as_posix().startswith("//") or not path.is_file():
        raise ValueError("Choose an existing regular local file.")
    return path


def snapshot(paths: Sequence[Path]) -> tuple[os.stat_result, ...]:
    stats = tuple(path.stat() for path in paths)
    if not all(stat.S_ISREG(item.st_mode) for item in stats):
        raise ValueError("Choose regular local files.")
    return stats


def _identity(info: os.stat_result) -> tuple[int, ...]:
    # Ignore access time, since our own reads can update it.
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def ensure_unchanged(paths: Sequence[Path], before: Sequence[os.stat_result]) -> None:
    message = "Input changed during review. Discard this result and use a stable source."
    try:
        after = snapshot(paths)
    except (OSError, ValueError, RuntimeError) as exc:
        raise SourceChanged(message) from exc
    if len(before) != len(after) or any(
        _identity(left) != _identity(right) for left, right in zip(before, after)
    ):
        raise SourceChanged(message)
