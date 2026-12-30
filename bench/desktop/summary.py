"""Aggregate a sweep; thresholds in limbs, times in ns per complete product."""
import csv
import statistics
import sys
from pathlib import Path

values = {}
with Path(sys.argv[1]).open() as f:
    for row in csv.DictReader(f):
        key = (row["language"], int(row["bits"]), int(row["mode"]), int(row["width"]))
        leaf = int(row["leaf"])
        data = values.setdefault(key, {}).setdefault(leaf, {})
        index = int(row["sample"])
        if index in data or int(row["elapsed_ns"]) <= 0:
            raise ValueError(row)
        data[index] = int(row["elapsed_ns"]) / (16 * int(row["repetitions"]))


def at(lang, bits, mode, width, threshold):
    options = values[lang, bits, mode, width]
    leaf = max(k for k in options if k <= threshold)
    group = options[leaf]
    if set(group) != set(range(10)):
        raise ValueError((lang,bits,mode,width,leaf))
    return statistics.median(group.values())


sizes = sorted({key[1] for key in values})
for lang in ("cpp", "rs"):
    for mode, width in ((0,32),(0,64),(1,32),(1,64),(3,32),(4,64)):
        # Equal weight for each problem size. Values >1 improve over schoolbook.
        print(lang,mode,width,end=": ")
        for cutoff in (8,16,24,32,48,64):
            ratios = [at(lang,b,mode,width,512) / at(lang,b,mode,width,cutoff) for b in sizes]
            print(f"{cutoff}={statistics.geometric_mean(ratios):.3f}",end=" ")
        print()
    print("bits core W32-school W32-L16 W32-L32 W64-school W64-L24 W64-L32")
    for b in sizes:
        med = [at(lang,b,2,32,512)]
        for mode,width in ((3,32),(4,64)):
            med.extend(at(lang,b,mode,width,t) for t in (512,16 if width==32 else 24,32))
        print(lang,b,*(round(t) for t in med))
