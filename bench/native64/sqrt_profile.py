"""Compare exact W64 square roots and validate both outputs against Python."""
import math
from pathlib import Path
import random
import subprocess as sp
import sys

from small import STEPS, shift, insert as small
from pair_ops import ROOT, SRC, EXT, build, compare


def insert(dst):
    for file, name, start, end in (
        ("cpp/razryad.hpp", "sqrt.hpp", "    std::pair<BigUint, BigUint> sqrtrem()", "    static BigUint factorial("),
        ("rust/src/lib.rs", "sqrt.rs", "    pub fn sqrtrem(&self) -> (Self, Self)", "    /// n! for"),
    ):
        p = dst / file
        s = p.read_text(encoding="utf8")
        a = s.index("\n", s.index("{", s.index(start))) + 1
        if s.count(start) != 1 or a >= s.index(end):
            raise ValueError(file)
        p.write_text(s[:a] + (SRC / name).read_text(encoding="utf8") + s[a:], encoding="utf8")


def answer(n):
    r = math.isqrt(n)
    return f"{r} {n-r*r}"


def cases():
    rng = random.Random(173)
    yield from range(1024)
    for k in (8, 16, 32, 64):
        b = 1 << (64*k)
        # Just below the square the tentative quotient is B, not B-1.
        square = ((b + 8)*b)**2
        yield square - 1
        yield square
        yield square + 1
    for words in (*range(1, 81), 96, 127, 128, 129, 255, 256, 257, 512):
        for offset in (0, 1, 2, 31, 32, 33, 62, 63):
            bits = words * 64 - offset
            for n in (1 << bits, (1 << bits) - 1, (1 << (bits-1)) | rng.getrandbits(bits-1)):
                yield n
                root = math.isqrt(n)
                for k in (root, root+1):
                    yield k*k-1
                    yield k*k
                    yield k*k+1
    for _ in range(50000):
        n = rng.getrandbits(rng.randint(1, 4096))
        yield n
        yield math.isqrt(n)**2 + rng.choice((-1, 0, 1)) if n else 0


def verify(drivers):
    import itertools
    stream = cases()
    count = 0
    while batch := list(itertools.islice(stream, 512)):
        data = "".join(f"sqrtrem {n}\n" for n in batch).encode()
        expected = [answer(n) for n in batch]
        for exe in drivers:
            got = sp.check_output([exe], input=data, timeout=120).decode().splitlines()
            if len(got) != len(batch):
                raise ValueError((exe, count, len(got)))
            for i, (x, y) in enumerate(zip(got, expected)):
                if x != y:
                    raise ValueError((exe, count+i, batch[i], x, y))
        count += len(batch)
    print(count, "exact sqrtrem answers per driver")


if __name__ == "__main__":
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(20000)
    if len(sys.argv) > 2:
        verify(sys.argv[1:])
    elif len(sys.argv) == 2:
        dst = Path(sys.argv[1]).resolve()
        if not dst.is_relative_to((ROOT / "build").resolve()):
            raise ValueError("use a generated profile")
        insert(dst)
    else:
        dst = ROOT / "build/r173" / ("win" if EXT else "linux")
        for stage in ("old", "new"):
            for fn in (*STEPS, shift, small):
                fn(dst / stage)
        insert(dst / "new")
        before = build(dst / "old")
        after = build(dst / "new")
        rng = random.Random(173)
        data = {}
        for bits in (64, 128, 192, 256, 512, 768, 1024, 2048, 4096, 8192, 16384):
            values = [rng.getrandbits(bits-1) | (1 << (bits-1)) for _ in range(16)]
            data["sqrtrem", bits] = [(f"{n} 0 0 0", answer(n)) for n in values]
        for lang, a, b in zip(("cpp", "rs"), before, after):
            compare({"old": a, "new": b}, data, dst / (lang + ".csv"))
        new = dst / "new"
        verify([new / ("replay" + EXT), new / "target/release/examples" / ("replay" + EXT)])
