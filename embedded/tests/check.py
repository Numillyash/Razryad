"""Differential checks including unchanged outputs and canonical zero."""
import random
import subprocess
import sys
from pathlib import Path


def vectors(n, count):
    rng = random.Random(135 + n)
    bits = 16*n
    limit = (1 << bits) - 1
    edges = [0, 1, 2, 3, limit, limit-1, limit//2, 1 << (bits-1), 65535]
    edges += [-x for x in edges]

    def encode(v):
        return [int(v < 0)] + [(abs(v) >> (16*i)) & 65535 for i in range(n)]

    for i in range(count):
        if i < len(edges)**2:
            a,b = edges[i//len(edges)], edges[i%len(edges)]
        else:
            k = rng.randrange(1,bits+1)
            a = rng.getrandbits(k if i%3 else bits)
            b = rng.getrandbits(bits-k if i%3 == 1 else bits)
            if i%7 == 0:
                b = rng.choice(edges)
            a *= rng.choice((-1,1))
            b *= rng.choice((-1,1))
        src = encode(a) + encode(b)
        if not a:
            src[0] = 1  # negative zero must normalize
        result = [(a>b)-(a<b)]
        for v in (a+b,a-b,a*b):
            ok = abs(v) <= limit
            result += [int(ok)] + encode(v if ok else a)
        r = a % abs(b) if b else b
        q = (a-r)//b if b else a
        result += [int(bool(b))] + encode(q) + encode(r)
        yield " ".join(map(str,src)), " ".join(map(str,result))


def main():
    if not sys.argv[1:]:
        raise SystemExit("check.py HOST ...")
    for n,count in ((1,25000),(8,70000),(32,5000),(128,1500)):
        rows = list(vectors(n,count))
        text = "".join(x+"\n" for x,_ in rows)
        for driver in sys.argv[1:]:
            p = subprocess.run([Path(driver).resolve(),str(n)],input=text,text=True,
                               stdout=subprocess.PIPE,timeout=180,check=True)
            for (src,want),got in zip(rows,p.stdout.splitlines(),strict=True):
                if want!=got:
                    raise ValueError((driver,n,src,want,got))
            print(driver,n*16,count,"OK")


if __name__=="__main__":
    main()
