"""Paired medians: W32 time divided by W64 time, excluding setup."""
import csv
import statistics
import sys
from pathlib import Path

values = {}
with Path(sys.argv[1]).open() as f:
    for row in csv.DictReader(f):
        key = row["op"],int(row["bits_or_n"])
        group = values.setdefault(key,{})
        index = row["language"],int(row["width"]),int(row["sample"])
        dt = int(row["elapsed_ns"])
        count = int(row["inputs"])*int(row["repetitions"])
        if index in group or dt<=0 or count<=0:
            raise ValueError(row)
        group[index] = dt/count
if len(values)!=164:
    raise ValueError("incomplete matrix")
print("|op|bits/n|C++32|C++64|ratio|Rust32|Rust64|ratio|")
print("|---|"+"---:|"*7)
for (op,n),g in sorted(values.items()):
    if len(g)!=48:
        raise ValueError((op,n))
    line=[op,str(n)]
    for lang in ("cpp_timer","rs"):
        a,b=([g[lang,w,i] for i in range(12)] for w in (32,64))
        line.extend(f"{v:.2f}" for v in (statistics.median(a),statistics.median(b),
                    statistics.median(x/y for x,y in zip(a,b))))
    print("|"+"|".join(line)+"|")
