"""Compare selected local files by size and SHA-256 without reading directories."""
import argparse
import hashlib
import json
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


def inventory(files: list[str]) -> dict:
    seen = {}
    sizes = []
    duplicates = {}
    for index, name in enumerate(files, 1):
        path = local_file(name)
        size = path.stat().st_size
        sizes.append(size)
        digest = file_hash(path)
        if digest in seen:
            duplicates[index] = seen[digest]
        else:
            seen[digest] = index
    unique = sum(sizes[i-1] for i in seen.values())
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
