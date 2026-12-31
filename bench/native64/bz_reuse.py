"""Compare the original and buffer-reusing BZ builds, not the public profile."""
import sys
from bz import STEPS, shift, small, sqrt, insert, ROOT, build, compare, EXT, cases, specialize

OUT = ROOT / "build/r177" / ("win" if EXT else "linux")


def prepare(stage, leaf=128):
    dst = OUT / stage
    for fn in (*STEPS, shift, small, sqrt, insert):
        fn(dst)
    specialize(dst, leaf, reuse=stage != "old")
    return build(dst)


if __name__ == "__main__":
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(50000)
    if sys.argv[1:] == ["--stress"]:
        prepare("stress", 2)
    else:
        old = prepare("old")
        new = prepare("new")
        data = dict(cases())
        for lang, a, b in zip(("cpp", "rust"), old, new):
            compare({"old": a, "new": b}, data, OUT / (lang + ".csv"))
