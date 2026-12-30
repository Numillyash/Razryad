"""Paired W64 C++ benchmark utilities. No arithmetic in the Python timer."""
import csv
import random
import statistics
import subprocess as sp
from build import ROOT, SRC, EXT
from run import batch, groups


def compile_cpp(directory, target, source=SRC/"timer.cpp", flags=()):
    exe=directory/(target+EXT)
    sp.run(["g++","-O3","-std=c++17","-DNDEBUG",*flags,"-I",directory/"cpp",
            source,"-o",exe],check=True)
    return exe


def compare(drivers,data,path):
    keys=list(data)
    rng=random.Random(144)
    counts={k:1 for k in keys}
    for target in (100000,3500000):
        pilot=[batch(exe,keys,data,counts) for exe in drivers.values()]
        counts={k:min(100000,max(1,round(target*counts[k]/max(1,min(t[k] for t in pilot)))))
                for k in keys}
    order=list(drivers)
    results={(k,name):[] for k in keys for name in order}
    with path.open("w",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow("sample engine op bits count repeats elapsed_ns".split())
        for sample in range(12):
            rng.shuffle(keys)
            for name in order:
                for k,ns in batch(drivers[name],keys,data,counts).items():
                    writer.writerow([sample,name,k[0] if len(k)==2 else k[2],k[1],len(data[k]),counts[k],ns])
                    results[k,name].append(ns/(len(data[k])*counts[k]))
            order.append(order.pop(0))
    for k in sorted(keys):
        times=[statistics.median(results[k,name]) for name in drivers]
        print(*k, *(round(x,1) for x in times), round(times[0]/times[-1],2))


def square_div():
    from accelerated import accelerated
    dst=ROOT/"build/r143"/("win" if EXT else "linux")
    accelerated(dst)
    drivers={"baseline":compile_cpp(dst,"base",flags=["-DRZ_NO_DIVQ","-DRZ_NO_TRIANGLE"]),
             "candidate":compile_cpp(dst,"candidate")}
    data={k:v for k,v in groups() if k[0] in ("square","divrem","sqrtrem","format","pow")}
    rng=random.Random(143)
    for bits in (128,512,2048,8192):
        rows=[]
        for i in range(16):
            a=rng.getrandbits(bits-1)|(1<<(bits-1))
            b=rng.getrandbits(63)|(1<<63)
            q,r=divmod(a,b)
            rows.append((f"{a} {b} 0 0",f"{q} {r}"))
        data["divrem",bits,"divrem64"]=rows
    compare(drivers,data,dst/"square-div.csv")


if __name__=="__main__":
    square_div()
