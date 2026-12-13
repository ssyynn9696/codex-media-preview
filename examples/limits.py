"""Demonstrate when to read originals. Uses only temporary synthetic data."""
from pathlib import Path
from hashlib import sha256
import json
import subprocess
import sys
import tempfile


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts"


def run(tool, *args):
    return subprocess.check_output([sys.executable, "-B", str(SCRIPTS / tool), *map(str, args)])


def varied_logs(folder):
    log = folder / "sample.log"
    for copies in [1, 2, 5, 20, 200]:
        data = b"".join(f"event {i:04d} ready\n".encode() * copies for i in range(200 // copies))
        log.write_bytes(data)
        encoded = run("repeats.py", log)
        report = json.loads(encoded)
        if report["complete"]:
            restored = b"".join(line.encode() * count for count, line in report["runs"])
            if restored != data:
                raise ValueError("Replay mismatch")
            outcome = f"{len(encoded)} review bytes"
        else:
            outcome = f"use original ({report['reason']})"
        print(f"{copies} copies per group, {len(data)} input bytes, {outcome}")


def missing_context(folder):
    # Here the same local edit means a different duration in each document.
    results = []
    for unit in ["seconds", "milliseconds"]:
        old = folder / f"{unit}-before.ini"
        new = folder / f"{unit}-after.ini"
        header = f"[service]\ntime_unit = {unit}\n"
        body = "".join(f"option_{i:02} = enabled\n" for i in range(100))
        old.write_bytes((header + body + "timeout = 30\n").encode())
        new.write_bytes((header + body + "timeout = 60\n").encode())
        results.append(run("changes.py", old, new))
    bodies = [item[item.index(b"@@ -"):] for item in results]
    print("Same change excerpt:", bodies[0] == bodies[1])
    print("Different version headers:", results[0] != results[1])
    print("Units visible in excerpt:", any(b"time_unit" in data for data in results))
    reviewed = sha256((folder / "seconds-before.ini").read_bytes()).hexdigest()
    check = subprocess.run([sys.executable, "-B", str(SCRIPTS / "changes.py"),
                            str(old), str(new), "--before-sha256", reviewed], stdout=subprocess.PIPE)
    if check.returncode != 1 or b"mismatch" not in check.stdout or b"@@" in check.stdout:
        raise ValueError("The wrong baseline was accepted")
    print("Wrong baseline refused:", check.stdout.decode().strip())
    print("Read the original unit declarations. 60 seconds and 60 ms differ by a factor of 1000.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        varied_logs(Path(tmp))
        missing_context(Path(tmp))
