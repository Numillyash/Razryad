"""Regenerate the result tables, using medians of batch times in microseconds."""
import csv
import statistics
from pathlib import Path

for series in ("windows","linux","gmp"):
    data={}
    with Path(__file__).with_name(f"leaf-{series}.csv").open() as f:
        for row in csv.DictReader(f):
            if series=="gmp":
                key=row["engine"]
                reps=int(row["repetitions"])
            else:
                key=row["backend"]+row["toom"]
                reps=int(row["repeats"])
            batch=data.setdefault(int(row["bits"]),{}).setdefault(key,{})
            i=int(row["sample"])
            if i in batch or int(row["elapsed_ns"])<=0:
                raise ValueError(row)
            batch[i]=int(row["elapsed_ns"])/(int(row["count"])*reps*1000)
    if len(data)!=(17 if series=="gmp" else 16):
        raise ValueError(series)
    print(f"### {series}\n")
    names=["portable","adx","gmp"] if series=="gmp" else ["portable0","adx0","portable1","adx1"]
    print("|bits|"+"|".join(names)+"|portable/ADX|")
    print("|---|"+"---:|"*(len(names)+1))
    for bits,groups in sorted(data.items()):
        if set(groups)!=set(names) or any(set(g)!=set(range(12)) for g in groups.values()):
            raise ValueError((series,bits))
        times=[statistics.median(groups[k].values()) for k in names]
        print(f"|{bits}|"+"|".join(f"{t:.3f}" for t in times)+f"|{times[0]/times[1]:.2f}|")
    print()
