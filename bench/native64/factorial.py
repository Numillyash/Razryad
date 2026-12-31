"""Packed odd product tree: build a private comparison or apply to generated W64."""
import math
from pathlib import Path
import subprocess as sp
import sys
from fibonacci import insert as fib, prepare, roots, binom, decimal, build, compare, ROOT, SRC, EXT


def insert(dst):
    for file, name, start, end in (
        ("cpp/razryad.hpp", "factor.hpp", "    static BigUint factorial(", "\npublic:\n    const std::vector<std::uint64_t>& words()"),
        ("rust/src/lib.rs", "factor.rs", "    /// n! for", "}\n\nimpl fmt::Display for BigUint"),
    ):
        p = dst / file
        s = p.read_text(encoding="utf-8")
        a = s.index(start)
        b = s.index(end, a)
        p.write_text(s[:a] + (SRC / name).read_text(encoding="utf-8") + s[b:], encoding="utf-8")


def verify(dst):
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(50000)
    drivers = (dst / ("replay" + EXT), dst / "target/release/examples" / ("replay" + EXT))
    acc = 1
    for start in range(0, 10001, 100):
        ns = range(start, min(start + 100, 10001))
        request = "".join(f"factorial {n}\n" for n in ns).encode()
        expected = []
        for n in ns:
            acc *= n or 1
            expected.append(str(acc))
        for exe in drivers:
            got = sp.check_output([exe], input=request, timeout=180).decode().splitlines()
            if got != expected:
                raise ValueError((exe, start))
    print("Both factorials 0..10000 OK")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        dst = Path(sys.argv[1]).resolve()
        if not dst.is_relative_to((ROOT / "build").resolve()):
            raise ValueError("use a generated profile")
        insert(dst)
    else:
        dst = ROOT / "build/r161" / ("win" if EXT else "linux")
        for stage in ("old", "new"):
            for fn in (prepare, roots, binom, decimal, fib):
                fn(dst / stage)
        insert(dst / "new")
        before = build(dst / "old")
        after = build(dst / "new")
        if hasattr(sys, "set_int_max_str_digits"):
            sys.set_int_max_str_digits(50000)
        data = {("factorial", n): [(f"0 0 {n} 0", str(math.factorial(n)))]
                for n in (0, 10, 20, 21, 50, 100, 250, 500, 1000, 2000, 5000, 10000)}
        for lang, a, b in zip(("cpp", "rs"), before, after):
            compare({"old": a, "new": b}, data, dst / (lang + ".csv"))
        verify(dst / "new")
