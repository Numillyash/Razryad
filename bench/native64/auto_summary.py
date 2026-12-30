"""Validate and summarize a complete compare_auto series."""
import csv
import statistics
import sys
from pathlib import Path
from compare_auto import groups


def summary(path):
    data={}
    with path.open() as src:
        for row in csv.DictReader(src):
            shape=int(row["bits_a"]), int(row["bits_b"])
            key=row["engine"],int(row["sample"])
            t=int(row["elapsed_ns"])
            k=int(row["count"])*int(row["repeats"])
            g=data.setdefault(shape,{})
            if key in g or t<=0 or k<=0:
                raise ValueError(row)
            g[key]=t/k
    if set(data)!={(n*64,m*64) for (n,m),_ in groups()}:
        raise ValueError("missing or unexpected shape")
    engines=[lang+"_"+mode for lang in ("cpp","rust") for mode in ("w32","school","auto")]
    if ("gmp",0) in next(iter(data.values())):
        engines.append("gmp")
    rounds=2*len(engines)
    print("|A|B|"+"|".join(engines)+"|")
    print("|---:"*(len(engines)+2)+"|")
    for (a,b),g in sorted(data.items()):
        if len(g)!=rounds*len(engines):
            raise ValueError((a,b))
        medians=[statistics.median(g[name,i] for i in range(rounds)) for name in engines]
        print(f"|{a}|{b}|"+"|".join(f"{t/1000:.3f}" for t in medians)+"|")


if __name__=="__main__":
    summary(Path(sys.argv[1]))
