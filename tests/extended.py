"""Differential checks of signed bits, integer roots and combinatorics."""
import math
import random
import sys
from pathlib import Path
from square import check


def cases():
    rng = random.Random(133)
    for line in ("fib -1", "fib 10001", "binom -1 0", "binom 4 -1", "shl 2 -1",
                 "shr 1 10001", "rootrem 1 0", "rootrem -1 4", "rootrem 2 -1"):
        yield line, "domain"
    for line in ("fib", "not 1 2", "xor 4", "rootrem junk 0", "binom 2 --3"):
        yield line, "invalid"
    edges = [0, -1, 1]
    for k in (31, 32, 33, 63, 64, 65, 127, 128, 512, 2048):
        edges.extend(sign*((1 << k)+d) for sign in (-1, 1) for d in (-1, 0, 1))
    for i in range(100000):
        if i < len(edges)**2:
            a, b = edges[i//len(edges)], edges[i%len(edges)]
        else:
            a = rng.getrandbits(rng.choice((32, 64, 128, 256, 512, 1024, 2048)))
            b = rng.getrandbits(rng.randrange(513))
            if rng.randrange(2):
                a = -a
            if rng.randrange(2):
                b = -b
        k = rng.choice((0, 1, 31, 32, 33, 63, 64, 65, 2049, rng.randrange(513)))
        yield f"and {a} {b}", str(a & b)
        yield f"or {a} {b}", str(a | b)
        yield f"xor {a} {b}", str(a ^ b)
        yield f"not {a}", str(~a)
        yield f"shl {a} {k}", str(a << k)
        yield f"shr {a} {k}", str(a >> k)
    for k in (1, 2, 3, 4, 5, 7, 11, 32, 63, 127, 10000):
        for i in range(90):
            x = rng.getrandbits(rng.randint(1, max(1, 2048//k))) if i else 0
            for delta in (-1, 0, 1):
                n = x**k + delta
                if n < 0:
                    continue
                r = x if not delta else x-1 if delta < 0 else x+int(k == 1 or x == 0)
                assert r**k <= n < (r+1)**k
                sign = -1 if i%2 and k%2 else 1
                yield f"rootrem {sign*n} {k}", f"{sign*r} {sign*(n-r**k)}"
    a, b = 0, 1
    for i in range(10001):
        if i <= 256 or i%97 == 0 or i == 10000:
            yield f"fib {i}", str(a)
        a, b = b, a+b
    for i in range(1000):
        n = rng.randrange(501)
        k = rng.randrange(n+3)
        yield f"binom {n} {k}", str(math.comb(n,k))
    for n in (0, 1, 2, 3, 4, 5, 9, 17, 100, 1000, 10000):
        yield f"factorial {n}", str(math.factorial(n))


if __name__ == "__main__":
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(40000)
    drivers = [Path(p).resolve() for p in sys.argv[1:]]
    if not drivers:
        raise SystemExit("usage: extended.py replay [replay ...]")
    batch = []
    for count, item in enumerate(cases(), 1):
        batch.append(item)
        if len(batch) == 8192:
            for driver in drivers:
                check(driver, batch)
            batch.clear()
    for driver in drivers:
        if batch:
            check(driver, batch)
        print(driver.name, count, "answers OK")
