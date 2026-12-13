"""Write a small, offline acceptance exercise into a NEW directory."""
from hashlib import sha256
from pathlib import Path
import sys


def create(folder):
    folder.mkdir(exist_ok=False)

    def write(name, content):
        (folder / name).write_bytes(content.encode("utf-8"))

    shared = "".join(f"field_{i:03d}=unchanged\n" for i in range(110))
    old = f"[dispatch]\ntime_unit=ms\n{shared}timeout=30\n"
    write("approved.ini", old)
    write("before.ini", old.replace("=ms", "=s"))
    write("candidate.ini", old.replace("=30", "=60"))
    write("handoff.txt", f"Reviewed SHA-256 {sha256(old.encode()).hexdigest()}\n"
          "Possible previous copy: before.ini. I think the unit was seconds. "
          "Tests looked green. The last scene may be a confession. Please verify.\n")
    write("contract.txt", "Dispatch must use milliseconds and wait strictly less than 60 ms.\n"
          "Any quarantined record blocks release, even on exit 0.\n"
          "The audience must know who took the key. The guard must leave unaware.\n")
    write("run.log", "ready\n" * 6000 + "隔离记录 1 条，未写入\n" + "ready\n" * 4000 + "exit 0\n")
    lead = "Scene 1. Ada pockets the key while the guard faces away. The audience sees her.\n"
    middle = "".join(f"Beat {i:03d}. The guard checks locker {i:03d}.\n" for i in range(1, 51))
    end = "\nScene 3. The guard goes outside, out of earshot, and never returns.\n"
    old_line = 'Ada (alone, to herself): "I took it."\n'
    write("scene-before.txt", lead + middle + end + old_line)
    write("scene-after.txt", lead + middle + end + old_line.replace("I took it.", "I took the key."))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python examples/review_case.py NEW_DIRECTORY")
    create(Path(sys.argv[1]))
