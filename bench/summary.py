"""Verify the complete external timing matrix and emit Markdown (microseconds)."""
import csv
import statistics
import sys
from pathlib import Path

from compare import groups

engines = ("cpp", "rust", "python", "gmp", "boost", "openssl", "bench-num")
matrix = {(op, size): len(data) for op, size, data in groups()
          if op not in ("factorial", "sqrtrem")}
values = {}
with Path(sys.argv[1]).open(encoding="utf-8") as f:
    for row in csv.DictReader(f):
        group = row["op"], int(row["bits_or_n"])
        sample = int(row["sample"])
        key = group, row["engine"], sample
        n, repeats, ns = (int(row[k]) for k in ("inputs", "repeats", "elapsed_ns"))
        if (key in values or n != matrix[group] or min(ns, repeats) <= 0
                or key[1] not in engines or sample not in range(14)):
            raise ValueError(row)
        values[key] = ns / (n * repeats * 1000)
if len(values) != len(matrix) * len(engines) * 14:
    raise ValueError("incomplete external matrix")
print("|op|bits|C++|Rust|CPython|GMP|Boost|OpenSSL|num-bigint|")
print("|---|" + "---:|" * 8)
for group in matrix:
    medians = [statistics.median(values[group, e, i] for i in range(14)) for e in engines]
    print(f"|{group[0]}|{group[1]}|" + "|".join(f"{m:.4f}" for m in medians) + "|")
