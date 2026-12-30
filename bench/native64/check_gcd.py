"""Adversarial W64 batches: equal prefixes, signed inputs, limb skew and near cancellation."""
import math
import random
import sys
import subprocess as sp
from pathlib import Path


def cases(seed):
    rng = random.Random(seed)
    for n in (3,4,5,8,16,32,64,128):
        B = 1 << (64*n)
        for k in (0,1,29,30,31,32,33,62,63,64,65,127,128):
            v = (B >> k) - 1
            for delta in (-1,0,1):
                yield B-1, v+delta
                yield -((1<<k)*v+delta), -v
                yield v+delta, -B
        for _ in range(100):
            high = (B>>1) | rng.getrandbits(64*n-1)
            mask = (B>>64)-1
            low = rng.getrandbits(64*n-64)
            yield high, (high & ~mask) | low
            yield high, low
            yield -high, high * rng.choice((3,7,65537)) + rng.randint(-1,1)
    x,y=0,1
    while y.bit_length()<=8192:
        if y.bit_length()%64 in (0,1,63):
            yield x,y
            yield -3*x,3*y
        x,y=y,x+y


def main():
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(20000)
    if not sys.argv[1:]:
        raise SystemExit("check_gcd.py replay ...")
    for exe in sys.argv[1:]:
        data,expected=[],[]
        for x,y in cases(143):
            for fn in (math.gcd,math.lcm):
                data.append(f"{fn.__name__} {x} {y}\n")
                expected.append(str(fn(x,y)))
        for start in range(0,len(data),128):
            rows=data[start:start+128]
            out=sp.check_output([Path(exe).resolve()],input="".join(rows).encode(),timeout=90)
            for i,(got,want) in enumerate(zip(out.decode().splitlines(),expected[start:start+128],strict=True)):
                if got!=want:
                    raise ValueError((exe,start+i,rows[i]))
        print(exe,len(data),"answers OK")


if __name__=="__main__":
    main()
