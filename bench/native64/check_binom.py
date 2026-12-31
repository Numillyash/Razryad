"""Exact parity at strategy boundaries, symmetry and dense small n."""
import math
import random
import subprocess
import sys
from pathlib import Path


def cases():
    for n in range(257):
        for k in range(n+2):
            yield n,k
    for n in (257,512,1000,1023,1024,1025,2048,2559,2560,3839,3840,3841,5000,9999,10000):
        for k in (0,1,2,63,64,65,95,96,97,n//40-1,n//40,n//40+1,n//2):
            yield n,k
            yield n,n-k
    rng=random.Random(156)
    for _ in range(10000):
        n=rng.randrange(10001)
        yield n,rng.randrange(n+1)


if __name__=="__main__":
    if not sys.argv[1:]:
        raise SystemExit("check_binom.py replay ...")
    pairs=list(cases())
    data="".join(f"binom {n} {k}\n" for n,k in pairs)
    expected=[str(math.comb(n,k)) for n,k in pairs]
    for driver in sys.argv[1:]:
        got=subprocess.check_output([Path(driver).resolve()],input=data.encode(),timeout=240)
        for args,x,y in zip(pairs,expected,got.decode().splitlines(),strict=True):
            if x!=y:
                raise ValueError((driver,args,x,y))
        print(driver,len(pairs),"answers OK")
