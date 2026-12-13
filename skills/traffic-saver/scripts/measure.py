"""Compare selected local files by size and SHA-256 without reading directories."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

from local_inputs import SourceChanged, ensure_unchanged, local_file, snapshot


def file_hash(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        # Do not chase the end of a file that is growing faster than we read it.
        remaining = os.fstat(stream.fileno()).st_size
        while chunk := stream.read(min(1024 * 1024, remaining + 1)):
            remaining -= len(chunk)
            if remaining < 0:
                raise SourceChanged("Source grew during hashing.")
            result.update(chunk)
        if remaining:
            raise SourceChanged("Source ended early during hashing.")
    return result.hexdigest()


def _classify(paths: list[Path], sizes: list[int], fingerprints: bool):
    counts = Counter(sizes)
    seen = {}
    duplicates = {}
    hashes = []
    for index, (path, size) in enumerate(zip(paths, sizes, strict=True), 1):
        # Unequal lengths prove inequality. Skip those reads unless explicitly requested.
        digest = file_hash(path) if fingerprints or counts[size] > 1 else None
        if fingerprints:
            hashes.append(digest)
        key = (size, digest)
        first = seen.setdefault(key, index)
        if first != index:
            duplicates[index] = first
    return duplicates, hashes


def duplicate_map(paths: list[Path], sizes: list[int]) -> dict[int, int]:
    """Group byte-identical files. Caller checks stability across the entire review."""
    return _classify(paths, sizes, False)[0]


def _inventory(paths: list[Path], sizes: list[int], fingerprints: bool) -> dict:
    duplicates, hashes = _classify(paths, sizes, fingerprints)
    total = sum(sizes)
    redundant = sum(sizes[i-1] for i in duplicates)
    result = {"files": len(paths), "bytes": total, "unique_bytes": total - redundant,
              "duplicate_bytes": redundant, "duplicate_of": duplicates}
    if fingerprints:
        result["sha256"] = hashes
    return result


def compare(inputs: list[str], review: list[str], fingerprints: bool = False) -> dict:
    paths = [local_file(name) for name in inputs + review]
    before = snapshot(paths)
    sizes = [info.st_size for info in before]
    n = len(inputs)
    source = _inventory(paths[:n], sizes[:n], fingerprints)
    result = {"inputs": source, "unit": "local file bytes, excluding transport"}
    if review:
        output = _inventory(paths[n:], sizes[n:], fingerprints)
        result["review"] = output
        result["difference_bytes"] = source["bytes"] - output["bytes"]
    ensure_unchanged(paths, before)
    return result


def inventory(files: list[str]) -> dict:
    return compare(files, [])["inputs"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", help="Local paths, in order")
    parser.add_argument("--compare", nargs="+", help="Review files to compare with input files")
    parser.add_argument("--sha256", action="store_true", help="Also fingerprint each input, in order")
    args = parser.parse_args()
    try:
        result = compare(args.inputs, args.compare or [], args.sha256)
    except SourceChanged:
        parser.exit(1, "Input changed while measuring. Use a stable source.\n")
    except (OSError, ValueError, RuntimeError):
        parser.exit(2, "Cannot read an input. Select regular local files only.\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
