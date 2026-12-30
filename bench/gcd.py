"""Build the base and candidate from tracked sources. Run from repository root."""
import csv
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

from compare import groups, measure, reference, OPS

BASE = "8a99fe0"
SUFFIX = ".exe" if os.name == "nt" else ""


def build(root, out):
    out.mkdir()
    lib = out / "librazryad.rlib"
    rust = ["rustc", "--edition=2021", "-O"]
    subprocess.run([*rust, "--crate-name", "razryad", "--crate-type=rlib",
                    root/"rust/src/lib.rs", "-o", lib], check=True)
    for name, cpp, rs in (("timer", "bench/native.cpp", "rust/examples/timing.rs"),
                          ("heap", "bench/heap.cpp", "bench/heap.rs")):
        # Keep MinGW's C++ runtime and replacement new/delete in one module.
        flags = ["-static-libstdc++", "-static-libgcc"] if os.name == "nt" else []
        subprocess.run(["g++", "-std=c++17", "-O3", "-DNDEBUG", *flags, "-I", root/"cpp",
                        root/cpp if name == "timer" else cpp, "-o", out/("cpp"+name+SUFFIX)],
                       check=True)
        subprocess.run([*rust, "--extern", f"razryad={lib}", root/rs if name == "timer" else rs, "-o", out/("rust"+name+SUFFIX)],
                       check=True)


def run(tmp):
    old = tmp / "base"
    for path in ("cpp/razryad.hpp", "rust/src/lib.rs", "rust/src/words.rs", "rust/examples/timing.rs", "bench/native.cpp"):
        dest = old / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(subprocess.check_output(["git", "show", f"{BASE}:{path}"]))
    build(old, tmp/"before")
    build(Path.cwd(), tmp/"after")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("op bits language version sample ns_per_op median_allocations max_peak_bytes".split())
    for op, bits, data in groups():
        if op not in ("gcd", "lcm"):
            continue
        answers = list(reference(OPS[op], data))
        request = "".join(f"{op} {a} {b}\n" for a, b in data)
        for lang in ("cpp", "rust"):
            versions = ["before", "after"]
            stats = {}
            for v in versions:
                exe = tmp/v/(lang+"heap"+SUFFIX)
                rows = subprocess.check_output([exe], input=request, text=True).splitlines()
                counts, peaks, results = zip(*(row.split() for row in rows))
                if list(results) != answers:
                    raise ValueError((op, bits, lang, v))
                stats[v] = statistics.median(map(int, counts)), max(map(int, peaks))
            for sample in range(12):
                for v in versions:
                    exe = tmp/v/(lang+"timer"+SUFFIX)
                    repeats = {64: 1024, 256: 128, 1024: 8, 2048: 4}[bits]
                    ns = measure(lang, exe, op, data, repeats, answers)
                    writer.writerow([op, bits, lang, v, sample, ns/(repeats*len(data)), *stats[v]])
                versions.reverse()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
