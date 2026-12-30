"""Differential GCD/LCM coverage including limb boundaries and shared powers of two."""
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path


def cases():
    rng = random.Random(131)
    for k in (0, 1, 31, 32, 33, 63, 64, 65, 95, 96, 127, 128, 1023, 2047):
        a = 1 << k
        for b in (0, a, a - 1, a + 1, 3*a, (1 << 2048) - 1):
            yield a, b
            yield -b, a
    yield 0, 0
    a, b = 0, 1
    while b.bit_length() <= 2048:
        yield a, -b
        a, b = b, a+b
    for i in range(100000):
        n = rng.choice((8, 32, 63, 64, 65, 96, 128, 256, 512, 1024, 2048))
        m = rng.randint(1, n) if i % 3 else n
        k = rng.randrange(m) if i % 5 == 0 else 0
        common = (rng.getrandbits(k) | 1) if i % 2 else 1 << k
        a = rng.getrandbits(n-k) * common
        b = rng.getrandbits(m-k) * common
        yield (-a if rng.randrange(2) else a), (-b if rng.randrange(2) else b)


def main():
    if not sys.argv[1:]:
        raise SystemExit("usage: gcd.py replay [replay ...]")
    with tempfile.TemporaryFile() as inputs, tempfile.TemporaryFile() as expected:
        for a, b in cases():
            for fn in (math.gcd, math.lcm):
                inputs.write(f"{fn.__name__} {a} {b}\n".encode())
                expected.write(f"{fn(a,b)}\n".encode())
        for exe in sys.argv[1:]:
            inputs.seek(0)
            expected.seek(0)
            with tempfile.TemporaryFile() as output:
                subprocess.run([Path(exe).resolve()], stdin=inputs, stdout=output,
                               timeout=300, check=True)
                output.seek(0)
                inputs.seek(0)
                for i, answer in enumerate(expected, 1):
                    request = inputs.readline()
                    got = output.readline().replace(b"\r\n", b"\n")
                    if got != answer:
                        raise ValueError((exe, i, request, got, answer))
                if output.read(1):
                    raise ValueError("unexpected extra output")
                print(exe, i, "answers OK")


if __name__ == "__main__":
    main()
