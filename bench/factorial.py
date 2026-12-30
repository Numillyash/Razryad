"""Paired factorial timings vs b5b2d92, no decimal conversion inside timers."""
import csv
import math
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from compare import measure
from gcd import build, SUFFIX


def run(tmp):
    old = tmp / "base"
    for path in ("cpp/razryad.hpp", "rust/src/lib.rs", "rust/src/words.rs",
                 "rust/examples/timing.rs", "bench/native.cpp"):
        dest = old / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(subprocess.check_output(["git", "show", f"b5b2d92:{path}"]))
    build(old, tmp / "before")
    build(Path.cwd(), tmp / "after")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("n language version sample ns_per_op".split())
    for n, repeats in ((100, 256), (1000, 16), (10000, 1)):
        expected = [str(math.factorial(n))]
        for lang in ("cpp", "rust"):
            times = {"before": [], "after": []}
            for sample in range(10):
                for v in (list(times) if sample % 2 == 0 else list(reversed(times))):
                    exe = tmp/v/(lang+"timer"+SUFFIX)
                    ns = measure(lang, exe, "factorial", [(n, 0)], repeats, expected)
                    writer.writerow([n, lang, v, sample, ns/repeats])
                    times[v].append(ns/repeats)
            a, b = map(statistics.median, times.values())
            print(n, lang, f"{a/1000:.2f} -> {b/1000:.2f} us, {a/b:.2f}x", file=sys.stderr)


if __name__ == "__main__":
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(40000)
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
