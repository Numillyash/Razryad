"""Differential checks for signed squares, multiplication and Newton boundaries."""
import math
import random
import subprocess
import sys
from pathlib import Path


def cases():
    rng = random.Random(132)
    for i in range(100000):
        n = rng.choice((1, 8, 31, 32, 33, 63, 64, 65, 96, 128, 256, 512, 1024, 2048))
        x = rng.getrandbits(n)
        if i < 384:
            k = 32 * (i // 3 + 1)
            x = (1 << k) + i % 3 - 1
        elif i % 10 == 0:
            x = (1 << n) - rng.randint(1, 16)
        elif i % 10 == 1:
            x = (1 << n) | (1 << rng.randrange(n))
        elif i % 10 == 2:
            x = rng.getrandbits(32) * ((1 << n) - 1) // (2**32 - 1)
        if i % 2:
            x = -x
        square = x*x
        yield f"square {x}", str(square)
        y = rng.getrandbits(rng.choice((1, 32, n, n+1))) * rng.choice((-1, 1))
        yield f"mul {x} {y}", str(x*y)
        if i < 384 or i % 8 == 0:
            for z in (square - 1, square, square + 1):
                if z >= 0:
                    root = math.isqrt(z)
                    yield f"sqrtrem {z}", f"{root} {z-root*root}"


def check(exe, batch):
    text = "".join(line + "\n" for line, _ in batch)
    out = subprocess.run([exe], input=text, text=True, capture_output=True, timeout=120)
    if out.returncode:
        raise RuntimeError((exe, out.returncode, out.stderr[:500]))
    for (line, expected), actual in zip(batch, out.stdout.splitlines(), strict=True):
        if actual != expected:
            raise ValueError((exe, line, expected, actual))


if __name__ == "__main__":
    drivers = [Path(p).resolve() for p in sys.argv[1:]]
    if not drivers:
        raise SystemExit("usage: square.py replay [replay ...]")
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
