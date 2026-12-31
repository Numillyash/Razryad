"""Isolated W64 Burnikel-Ziegler experiment; never installed by abi/build.py."""
import random
import sys
from div_profile import STEPS, shift, small, sqrt, insert, ROOT, build, compare, EXT
from paired import SRC


def specialize(dst, leaf=128, reuse=False):
    for name, file, marker in (
        ("bz.hpp", "cpp/razryad.hpp", "        words::divmod_words(a.words_, b.words_, q, r);"),
        ("bz.rs", "rust/src/lib.rs", "        let (q, r) = words::divmod::<true>(&self.words, &other.words);"),
    ):
        p = dst / file
        s = p.read_text(encoding="utf8")
        if s.count(marker) != 1:
            raise ValueError(file)
        snippet = (SRC / name).read_text(encoding="utf8")
        if reuse:
            start = "            const auto h =" if name.endswith(".hpp") else "            let h ="
            snippet = snippet[:snippet.index(start)] + (SRC / name.replace("bz.", "bz_reuse.")).read_text(encoding="utf8")
        if snippet.count("n > 128 &&") != 1:
            raise ValueError(name)
        s = s.replace(marker, snippet.replace("n > 128 &&", f"n > {leaf} &&") + marker)
        p.write_text(s, encoding="utf8")


def cases():
    rng = random.Random(176)
    for n in (32, 64, 128, 256, 512, 1024):
        bits = n * 64
        for kind in ("dense", "short", "sparse"):
            rows = []
            for _ in range(4):
                b = (1 << (bits-1)) | rng.getrandbits(bits-1)
                a = (1 << (2*bits-1)) | rng.getrandbits(2*bits-1)
                if kind == "short":
                    a = (b << 63) + rng.randrange(b)
                elif kind == "sparse":
                    a = (b << bits) + rng.randrange(b)
                q, r = divmod(a, b)
                rows.append((f"{a} {b} 0 0", f"{q} {r}"))
            yield ("divrem", bits, kind), rows


if __name__ == "__main__":
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(50000)
    out = ROOT / "build/r176" / ("win" if EXT else "linux")
    if sys.argv[1:] == ["--stress"]:
        dst = out / "stress"
        for fn in (*STEPS, shift, small, sqrt, insert):
            fn(dst)
        specialize(dst, 2)
        build(dst)
        sys.exit(0)
    for stage in ("base", "bz"):
        for fn in (*STEPS, shift, small, sqrt, insert):
            fn(out / stage)
    specialize(out / "bz")
    base = build(out / "base")
    candidate = build(out / "bz")
    data = dict(cases())
    for lang, a, b in zip(("cpp", "rust"), base, candidate):
        compare({"base": a, "bz": b}, data, out / (lang + ".csv"))
