"""Differential checks of the five extended unsigned operations."""
import math
from pathlib import Path
import os
import subprocess as sp
import sys
from math_vectors import cases, WIDTHS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build/r181"


def row(w, n, a, b, e, d, f):
    bits = n*w

    def words(x):
        if x is None or x.bit_length() > bits:
            return "err"
        return " ".join(str((x >> (w*i)) & ((1 << w)-1)) for i in range(n))

    root = rem = None
    if d:
        lo, hi = 0, 1 << ((a.bit_length()+d-1)//d)
        while hi-lo > 1:
            mid = (lo+hi)//2
            if mid**d <= a:
                lo = mid
            else:
                hi = mid
        root, rem = lo, a-lo**d
    req = f"{w} {n} {e} {d} {f} {words(a)} {words(b)}"
    results = (math.gcd(a,b), math.lcm(a,b), a**e, math.factorial(f) if f <= bits+1 else None, root, rem)
    return req, " ".join(map(words,results))


def verify(drivers):
    for w in WIDTHS:
        values = list(cases(w))
        values += [(1,0,0,0,0,0), (1,1,1,65535,65535,65535),
                   (1,2,3,65535,65535,256), (12,1,0,0,1,257)]
        rows = [row(w,*args) for args in values]
        data = "".join(x+"\n" for x,_ in rows)
        for driver in drivers:
            got = sp.check_output([driver], text=True, input=data, timeout=180)
            for i, ((x, expected), actual) in enumerate(zip(rows, got.splitlines(), strict=True)):
                if actual.strip()!=expected:
                    raise ValueError((driver,i,x,actual,expected))
            print(driver,w,len(rows),"OK")


if __name__=="__main__":
    if len(sys.argv)>1:
        verify(sys.argv[1:])
    else:
        OUT.mkdir(exist_ok=True,parents=True)
        name = "math.exe" if os.name=="nt" else "math"
        sp.run(["g++","-std=c++11","-O2","embedded/tests/math.cpp","-o",OUT/name],check=True,cwd=ROOT)
        sp.run(["cargo","build","--release","--offline","--locked","--example","math",
                "--manifest-path","embedded/Cargo.toml","--target-dir",OUT],check=True,cwd=ROOT)
        verify([OUT/name,OUT/"release/examples"/name])
