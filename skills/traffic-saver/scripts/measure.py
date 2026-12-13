"""Compare selected local files by size and SHA-256 without reading directories."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def local_file(name: str) -> Path:
    if name.startswith(("//", "\\\\")) or "://" in name:
        raise ValueError("Choose a local file, not a URL or network share.")
    path = Path(name)
    if path.resolve().as_posix().startswith("//") or not path.is_file():
        raise ValueError("Choose an existing regular file.")
    return path


def file_hash(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def duplicate_map(paths: list[Path], sizes: list[int]) -> dict[int, int]:
    counts = Counter(sizes)
    seen = {}
    duplicates = {}
    for index, (path, size) in enumerate(zip(paths, sizes), 1):
        # Distinct lengths already prove inequality. Avoid reading those files.
        digest = (size, file_hash(path) if counts[size] > 1 else None)
        if digest in seen:
            duplicates[index] = seen[digest]
        else:
            seen[digest] = index
    return duplicates


def inventory(files: list[str]) -> dict:
    paths = [local_file(name) for name in files]
    sizes = [p.stat().st_size for p in paths]
    duplicates = duplicate_map(paths, sizes)
    unique = sum(size for i, size in enumerate(sizes, 1) if i not in duplicates)
    return {"files": len(files), "bytes": sum(sizes), "unique_bytes": unique,
            "duplicate_bytes": sum(sizes) - unique, "duplicate_of": duplicates}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", help="Local paths, in order")
    parser.add_argument("--compare", nargs="+", help="Review files to compare with input files")
    args = parser.parse_args()
    try:
        source = inventory(args.inputs)
        result = {"inputs": source, "unit": "local file bytes, excluding transport"}
        if args.compare:
            output = inventory(args.compare)
            result["review"] = output
            result["difference_bytes"] = source["bytes"] - output["bytes"]
        print(json.dumps(result))
    except (OSError, ValueError, RuntimeError):
        parser.exit(2, "Cannot read an input. Select regular local files only.\n")


if __name__ == "__main__":
    main()
