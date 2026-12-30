"""Validate raw paired benchmark output and print median ns/op, never pooled."""
import csv
from itertools import product
from pathlib import Path
from statistics import median
import math
import sys


def read(path):
    samples = {}
    groups = list(product((32, 256, 1024, 2048), ("cmp", "neg", "add", "sub")))
    with Path(path).open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != len(groups) * 22:
        raise ValueError("expected 352 rows")
    for row in rows:
        bits = int(row["size_bits"])
        impl = row["impl"]
        key = bits, row["op"], impl
        payload = float(row["payload_bytes"])
        operands = 1 if row["op"] == "neg" else 2
        if payload != operands * (bits / 8 + (4 if impl == "tc" else 0)):
            raise ValueError(f"unexpected payload for seed 126: {row}")
        ns = float(row["ns_per_op"])
        if not math.isfinite(ns) or ns <= 0:
            raise ValueError(row)
        values = samples.setdefault(key, {})
        i = int(row["sample"])
        if i in values:
            raise ValueError(f"duplicate: {row}")
        values[i] = ns
    for bits, op in groups:
        sm, tc = (samples[bits, op, impl] for impl in ("sm", "tc"))
        if len(sm) != 11 or sm.keys() != tc.keys():
            raise ValueError(f"incomplete pairs: {bits}, {op}")
        print(f"{bits:4} {op} SM {median(sm.values()):7.2f} TC {median(tc.values()):7.2f}"
              f" TC/SM {median(tc[i]/sm[i] for i in sm):.2f}")


if __name__ == "__main__":
    read(sys.argv[1])
