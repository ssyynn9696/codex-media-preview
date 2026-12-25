"""Read-only inventory of one stable local project. Counts logical file bytes once per identity."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path


def _excluded(info):
    flags = getattr(info, "st_file_attributes", 0)
    # Windows offline and recall-on-open/data-access placeholders.
    if flags & (0x1000 | 0x40000 | 0x400000):
        return "offline"
    if stat.S_ISLNK(info.st_mode) or flags & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return "link_or_reparse"
    if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
        return "special"
    if not info.st_ino:
        return "unknown_identity"
    return None


def _stamp(info):
    # On Windows lstat and fstat may give different meanings to st_ctime.
    extra = getattr(info, "st_birthtime_ns", None) if os.name == "nt" else info.st_ctime_ns
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, extra


def _check(info, expected, directory=False):
    valid = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    if not valid or _excluded(info) or _stamp(info) != expected:
        raise ValueError("Input changed")


def _root(name):
    name = os.fspath(name)
    if not name or name.replace("\\", "/").startswith("//") or "://" in name:
        raise ValueError("Local project required")
    path = Path(name)
    if ".." in path.parts:
        raise ValueError("Use an unambiguous project path")
    path = path.absolute()
    if not path.name or path.as_posix().startswith("//"):
        raise ValueError("Choose a project directory")
    if os.name == "nt":
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3, 6):
            raise ValueError("Local drive required")
    return path


@contextmanager
def _directory(path):
    # Refuse links in ancestor components too. Use a directory descriptor where supported.
    if os.name == "nt":
        for item in (*reversed(path.parents), path):
            info = item.lstat()
            if not stat.S_ISDIR(info.st_mode) or _excluded(info):
                raise ValueError("Unsafe directory")
        yield path, info
        return
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd, os.fstat(fd)
    finally:
        os.close(fd)


def _stat(base, name):
    if os.name == "nt":
        # On Windows DirEntry.stat can return zero for the file identifier.
        return (base / name).lstat()
    return os.stat(name, dir_fd=base, follow_symlinks=False)


def _fingerprint(path, expected):
    digest = hashlib.sha256()
    with _directory(path.parent) as (base, _):
        _check(_stat(base, path.name), expected)
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
        if os.name == "nt":
            fd = os.open(path, flags)
        else:
            fd = os.open(path.name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=base)
        with os.fdopen(fd, "rb") as stream:
            _check(os.fstat(fd), expected)
            remaining = expected[2]
            while remaining:
                block = stream.read(min(remaining, 1024 * 1024))
                if not block:
                    raise ValueError("Input shortened")
                digest.update(block)
                remaining -= len(block)
            _check(os.fstat(fd), expected)
    return digest.digest()


def _duplicates(root, sizes, minimum, limit, skipped):
    groups = []
    hashed = 0
    for size, entries in sizes.items():
        if len(entries) < 2:
            continue
        hashes = defaultdict(list)
        for path, stamp in entries:
            try:
                digest = _fingerprint(path, stamp)
                hashes[digest].append((path, stamp))
                hashed += 1
            except (ValueError, OSError):
                skipped["changed_or_unreadable"] += 1
        for matches in hashes.values():
            if len(matches) > 1:
                groups.append((size, matches))
    # Recheck all reported matches after hashing, including earlier groups.
    result = []
    for size, matches in groups:
        names = []
        for path, stamp in matches:
            try:
                with _directory(path.parent) as (base, _):
                    _check(_stat(base, path.name), stamp)
                names.append(path.relative_to(root).as_posix())
            except (ValueError, OSError):
                skipped["changed_or_unreadable"] += 1
        if len(names) > 1:
            result.append({"file_bytes": size, "copies": len(names),
                           "sample_paths": sorted(names)[:3],
                           "omitted_paths": max(0, len(names) - 3)})
    result.sort(key=lambda g: -g["file_bytes"] * (g["copies"] - 1))
    return {"min_mib": minimum, "hashed_files": hashed, "groups": result[:limit],
            "omitted_groups": max(0, len(result) - limit)}


def inventory(directory, limit=10, duplicates=False, min_mib=2):
    if not 1 <= limit <= 100 or min_mib < 0:
        raise ValueError("Invalid limits")
    root = _root(directory)
    with _directory(root) as (_, info):
        initial = _stamp(info)
    seen = set()
    directories = {initial[:2]}
    totals, skipped = Counter(), Counter()
    sizes = defaultdict(list)
    aliases = 0
    stack = [(root, initial)]
    while stack:
        folder, expected = stack.pop()
        try:
            with _directory(folder) as (base, info):
                _check(info, expected, directory=True)
                with os.scandir(base) as stream:
                    names = sorted(entry.name for entry in stream)
                children = []
                for name in names:
                    try:
                        entry = _stat(base, name)
                    except OSError:
                        skipped["stat_error"] += 1
                        continue
                    reason = _excluded(entry)
                    if reason or entry.st_dev != initial[0]:
                        skipped[reason or "other_volume"] += 1
                        continue
                    if stat.S_ISDIR(entry.st_mode):
                        identity = (entry.st_dev, entry.st_ino)
                        if identity in directories:
                            skipped["repeated_directory"] += 1
                            continue
                        directories.add(identity)
                        children.append((folder / name, _stamp(entry)))
                        continue
                    key = (entry.st_dev, entry.st_ino)
                    top = "." if folder == root else folder.parts[len(root.parts)]
                    if key in seen:
                        aliases += 1
                        totals.setdefault(top, 0)
                        continue
                    seen.add(key)
                    totals[top] += entry.st_size
                    if duplicates and entry.st_size >= max(1, min_mib * 1024**2):
                        sizes[entry.st_size].append((folder / name, _stamp(entry)))
                stack.extend(reversed(children))
                after = folder.lstat() if os.name == "nt" else os.fstat(base)
                _check(after, expected, directory=True)
        except (ValueError, OSError):
            skipped["changed_or_unreadable_directory"] += 1
    report = {"files": len(seen), "logical_bytes": sum(totals.values()),
              "hardlink_aliases": aliases, "top": dict(totals.most_common(limit)),
              "omitted_top": max(0, len(totals) - limit),
              "unit": "Local logical bytes by first path. No deletion or upload estimate."}
    if duplicates:
        report["duplicates"] = _duplicates(root, sizes, min_mib, limit, skipped)
    report.update(skipped=dict(skipped), complete=not skipped)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", metavar="DIR")
    parser.add_argument("--limit", type=int, default=10, help="Show 1-100 top entries and groups")
    parser.add_argument("--duplicates", action="store_true", help="Hash equal-size candidates")
    parser.add_argument("--min-mib", type=int, default=2, help="Minimum nonempty file size in MiB")
    args = parser.parse_args()
    try:
        report = inventory(**vars(args))
    except (ValueError, OSError, RuntimeError):
        parser.exit(2, "Choose a readable local project directory and valid limits.\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
