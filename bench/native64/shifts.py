"""Signed shifts on W64: one output allocation, including negative rounding."""
import operator
import random
import sys
import subprocess as sp
from pathlib import Path
from bitwise import STEPS
from pair_ops import ROOT, SRC, EXT, build, compare


def insert(dst):
    for file, name, end in (
        ("cpp/razryad.hpp", "shifts.hpp", "    // Stein on two owned"),
        ("rust/src/lib.rs", "shifts.rs", "    /// Nonnegative binary gcd."),
    ):
        p = dst / file
        s = p.read_text(encoding="utf-8")
        a = s.index("\n", s.index("a << k == a * 2^k;")) + 1
        b = s.index(end, a)
        p.write_text(s[:a] + (SRC / name).read_text(encoding="utf-8") + "\n" + s[b:], encoding="utf-8")


OPS = {"shl": operator.lshift, "shr": operator.rshift}


def groups():
    rng = random.Random(164)
    for bits in (64, 256, 2048, 8192):
        for sign in (-1, 1):
            values = [sign * (rng.getrandbits(bits) | 1 << (bits - 1)) for _ in range(16)]
            for k in (37, 64, bits + 3):
                for op, fn in OPS.items():
                    yield (op, bits, f"{op}_{sign}_{k}"), [
                        (f"{a} 0 {k} 0", str(fn(a, k))) for a in values]


def verify(dst):
    drivers = (dst / ("replay" + EXT), dst / "target/release/examples" / ("replay" + EXT))
    rng = random.Random(164)
    for _ in range(100):
        req, expected = [], []
        for i in range(2000):
            bits = rng.choice((1, 32, 63, 64, 65, 127, 128, 256, 512, 2048))
            k = rng.choice((0, 1, 37, 63, 64, 65, bits, bits+1, 10000, rng.randrange(1024)))
            a = rng.getrandbits(bits) * rng.choice((-1, 1))
            if i % 4 == 0:
                a = -((1 << (bits + k)) - 1)  # round-up may carry past every retained word
            for op, fn in OPS.items():
                req.append(f"{op} {a} {k}\n")
                expected.append(str(fn(a, k)))
        data = "".join(req).encode()
        for exe in drivers:
            got = sp.check_output([exe], input=data, timeout=180).decode().splitlines()
            if len(got) != len(expected):
                raise ValueError((exe, len(got)))
            for i, (x, y) in enumerate(zip(got, expected)):
                if x != y:
                    raise ValueError((exe, req[i], x, y))
    print("Both providers: 200000 shift pairs OK")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        dst = Path(sys.argv[1]).resolve()
        if not dst.is_relative_to((ROOT / "build").resolve()):
            raise ValueError("use a generated profile")
        insert(dst)
    else:
        if hasattr(sys, "set_int_max_str_digits"):
            sys.set_int_max_str_digits(20000)
        dst = ROOT / "build/r165" / ("win" if EXT else "linux")
        for stage in ("old", "new"):
            for fn in STEPS:
                fn(dst / stage)
        insert(dst / "new")
        before = build(dst / "old")
        after = build(dst / "new")
        data = dict(groups())
        for lang, a, b in zip(("cpp", "rs"), before, after):
            compare({"old": a, "new": b}, data, dst / (lang + ".csv"))
        verify(dst / "new")
