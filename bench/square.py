"""Paired timings for product, square, Newton sqrtrem and fifth powers."""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

from compare import OPS, groups, measure, reference
from gcd import build, SUFFIX

BASE = "523e962"


def run(tmp):
    old = tmp / "base"
    for path in ("cpp/razryad.hpp", "rust/src/lib.rs", "rust/src/words.rs",
                 "rust/examples/timing.rs", "bench/native.cpp"):
        dest = old / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(subprocess.check_output(["git", "show", f"{BASE}:{path}"]))
    build(old, tmp / "before")
    build(Path.cwd(), tmp / "after")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("op bits language version sample ns_per_op".split())
    for op, bits, data in groups():
        if op not in ("mul", "sqrtrem", "pow"):
            continue
        experiments = [(op, data)]
        if op == "mul":
            experiments.append(("square", [(a, a) for a, _ in data]))
        for label, inputs in experiments:
            answers = list(reference(OPS[op], inputs))
            for lang in ("cpp", "rust"):
                modes = [("before", op), ("after", label)]
                if label == "square":
                    modes.append(("general", "mul"))
                repeats = {64: 512, 256: 256, 1024: 32, 2048: 8}[bits]
                if op != "mul":
                    repeats //= 4
                for sample in range(12):
                    for mode, command in modes:
                        folder = "before" if mode == "before" else "after"
                        exe = tmp / folder / (lang + "timer" + SUFFIX)
                        ns = measure(lang, exe, command, inputs, repeats, answers)
                        writer.writerow([label, bits, lang, mode, sample, ns/(repeats*len(inputs))])
                    modes.append(modes.pop(0))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
