"""Signed W64 comparison, with the same integer oracle for both providers."""
import random
import sys
from pathlib import Path
from factorial import insert as factorial, fib, prepare, roots, binom, decimal, build, compare, ROOT, SRC, EXT
from subprocess import check_output


def groups(ops, seed):
    rng = random.Random(seed)
    for bits in (64, 256, 2048, 8192):
        pairs = [(rng.getrandbits(bits) | 1 << (bits - 1),
                  rng.getrandbits(bits) | 1 << (bits - 1)) for _ in range(16)]
        for label, x, y in (("pp", 1, 1), ("pn", 1, -1), ("nn", -1, -1)):
            for op, fn in ops.items():
                yield (op, bits, op + "_" + label), [
                    (f"{a*x} {b*y} 0 0", str(fn(a*x, b*y))) for a, b in pairs]


def verify(dst, ops, seed):
    drivers = (dst / ("replay" + EXT), dst / "target/release/examples" / ("replay" + EXT))
    rng = random.Random(seed)
    for batch in range(100):
        req, expected = [], []
        for i in range(2000):
            bits = rng.choice((1, 31, 32, 63, 64, 65, 127, 128, 192, 256, 512, 1024, 2048, 4096))
            a = (1 << bits) + rng.randrange(-1, 2) if i % 3 == 0 else rng.getrandbits(bits)
            b = (a + rng.randrange(-1, 2) if i % 4 == 0 else
                 rng.getrandbits(rng.choice((0, 64, bits, bits // 2, bits * 2))))
            a *= rng.choice((-1, 1))
            b *= rng.choice((-1, 1))
            for op, fn in ops.items():
                req.append(f"{op.removeprefix('bit_')} {a} {b}\n")
                expected.append(str(fn(a, b)))
        data = "".join(req).encode()
        for exe in drivers:
            got = check_output([exe], input=data, timeout=180).decode().splitlines()
            if len(got) != len(expected):
                raise ValueError((exe, batch, len(got)))
            for i, (x, y) in enumerate(zip(got, expected)):
                if x != y:
                    raise ValueError((exe, seed, batch, i, req[i], x, y))
    print("Both providers: 200000 pairs OK", list(ops))


def experiment(task, steps, ops, seed):
    if len(sys.argv) == 2:
        dst = Path(sys.argv[1]).resolve()
        if not dst.is_relative_to((ROOT / "build").resolve()):
            raise ValueError("use a generated profile")
        steps[-1](dst)
        return
    dst = ROOT / "build" / task / ("win" if EXT else "linux")
    for stage in ("old", "new"):
        for fn in steps[:-1]:
            fn(dst / stage)
    steps[-1](dst / "new")
    before = build(dst / "old")
    after = build(dst / "new")
    data = dict(groups(ops, seed))
    for lang, a, b in zip(("cpp", "rs"), before, after):
        compare({"old": a, "new": b}, data, dst / (lang + ".csv"))
    verify(dst / "new", ops, seed)
