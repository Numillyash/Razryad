"""Linux-only: compare actual C++ W64 profiles with system GMP."""
import csv
import random
import subprocess as sp
from compare_auto import groups, batch
from build import ROOT, SRC
from profile_w64 import profile
from accelerated import accelerated

OUT=ROOT/"build/r142/gmp"


def main():
    drivers={}
    for name, setup in (("portable",profile),("adx",accelerated),("gmp",None)):
        dst=OUT/name
        dst.mkdir(parents=True,exist_ok=True)
        if setup:
            setup(dst)
        source=dst/"bench/native.cpp" if setup else ROOT/"bench/gmp.cpp"
        libs=[] if setup else ["-lgmpxx","-lgmp"]
        drivers[name]=dst/"timer"
        sp.run(["g++","-O3","-std=c++17","-DNDEBUG",source,*libs,"-o",drivers[name]],check=True)
    data={k:v for k,v in groups() if k[0]==k[1]}
    keys=list(data)
    rng=random.Random(144)
    counts={k:max(4,round(4000000/(8*(50+k[0]*k[1])))) for k in keys}
    order=list(drivers)
    with (OUT/"timings.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow("sample engine bits count repetitions elapsed_ns".split())
        for sample in range(12):
            rng.shuffle(keys)
            for name in order:
                for k,ns in batch(drivers[name],keys,data,counts).items():
                    writer.writerow([sample,name,k[0]*64,len(data[k]),counts[k],ns])
            order.append(order.pop(0))


if __name__=="__main__":
    import sys
    if hasattr(sys,"set_int_max_str_digits"):
        sys.set_int_max_str_digits(30000)
    main()
