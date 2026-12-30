"""Run from repository root: python bench/compare.py CPP_EXE RUST_EXE > results.csv"""
import argparse
import csv
import math
import operator
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path


def sqrtrem(a, _):
    s = math.isqrt(a)
    return s, a - s*s


OPS = dict(add=operator.add, sub=operator.sub, mul=operator.mul, divrem=divmod,
           gcd=math.gcd, lcm=math.lcm, pow=pow, sqrtrem=sqrtrem,
           factorial=lambda a, _: math.factorial(a))


def groups():
    rng = random.Random(129)
    for bits in (64, 256, 1024, 2048):
        def draw(n):
            return 1 << (n - 1) | rng.getrandbits(n - 1)
        pairs = [(draw(bits), draw(bits)) for _ in range(32)]
        for op in OPS:
            if op == "factorial":
                continue
            data = pairs
            if op == "divrem":
                data = [(a, draw(bits // 2)) for a, _ in pairs]
            if op == "pow":
                data = [(a, 5) for a, _ in pairs]
            yield op, bits, data
    for n in (100, 1000):
        yield "factorial", n, [(n, 0)]


def reference(fn, data):
    for a, b in data:
        val = fn(a, b)
        yield " ".join(map(str, val)) if isinstance(val, tuple) else str(val)


def measure(name, exe, op, data, repeats, expected):
    if name == "python":
        fn = OPS[op]
        for a, b in data:
            fn(a, b)
        start = time.perf_counter_ns()
        for _ in range(repeats):
            for a, b in data:
                fn(a, b)
        return time.perf_counter_ns() - start
    request = f"{op} {len(data)} {repeats}\n" + "".join(f"{a} {b}\n" for a, b in data)
    result = subprocess.run([exe], input=request, capture_output=True, text=True,
                            timeout=90, check=True).stdout.splitlines()
    if not result or result[1:] != expected:
        raise ValueError(f"{name} {op}: exact output mismatch; inputs {data[:1]}")
    return int(result[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cpp", type=Path)
    parser.add_argument("rust", type=Path)
    parser.add_argument("--external", type=Path, help="directory with gmp, boost, openssl and bench-num drivers")
    args = parser.parse_args()
    engines = dict(cpp=args.cpp.resolve(), rust=args.rust.resolve(), python=None)
    if args.external:
        for name in ("gmp", "boost", "openssl", "bench-num"):
            engines[name] = (args.external / name).resolve()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["op", "bits_or_n", "engine", "sample", "inputs", "repeats", "elapsed_ns"])
    for op, size, data in groups():
        if args.external and op in ("factorial", "sqrtrem"):
            continue
        expected = list(reference(OPS[op], data))
        # Reject any mismatch before collecting the first timing sample.
        for name, exe in engines.items():
            if exe is not None:
                measure(name, exe, op, data, 1, expected)
        counts = {}
        for name, exe in engines.items():
            n = 1
            while True:
                dt = measure(name, exe, op, data, n, expected)
                if dt >= 500000 or n >= 65536:
                    break
                n *= 8
            counts[name] = max(1, round(5000000 * n / max(dt, 1)))
        times = {key: [] for key in engines}
        for sample in range(2 * len(engines) if args.external else 9):
            order = list(engines)
            k = sample % len(order)
            for name in order[k:] + order[:k]:
                n = counts[name]
                dt = measure(name, engines[name], op, data, n, expected)
                out.writerow([op, size, name, sample, len(data), n, dt])
                times[name].append(dt / (n * len(data)))
        print(op, size, *(round(statistics.median(v), 1) for v in times.values()),
              file=sys.stderr)


if __name__ == "__main__":
    main()
