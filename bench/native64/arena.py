"""One shared workspace for normalized BZ and Karatsuba, experimental W64."""
import sys
import textwrap
from bz import STEPS, shift, small, sqrt, insert, ROOT, SRC, build, compare, EXT, cases, specialize

OUT = ROOT / "build/r178" / ("win" if EXT else "linux")


def arena(dst, leaf):
    # Reuse the generated Knuth loops: the upper half is already < v,
    # so exactly n quotient digits are needed and the leaf needs no padding.
    for file, ext, source, start, stop, marker in (
        ("cpp/razryad.hpp", "hpp", "cpp/razryad.hpp", "    const std::uint64_t top = v[n - 1];",
         "    // Unnormalize the remainder;", "            const auto h = n / 2;"),
        ("rust/src/lib.rs", "rs", "rust/src/words.rs", "    let top = v[n - 1];",
         "    // Unnormalize the remainder;", "            let h = n / 2;"),
    ):
        src = (dst / source).read_text(encoding="utf8")
        i = src.rindex(start)
        loop = src[i:src.index(stop, i)]
        loop = loop.replace("v.data()", "v").replace("u.data()", "u").replace("if QUOTIENT {", "{")
        code = (SRC / ("arena." + ext)).read_text(encoding="utf8")
        code = code.replace("LEAF", str(leaf)).replace("// KNUTH", "\n" + textwrap.indent(
            textwrap.dedent(loop).strip(), " " * (24 if ext == "hpp" else 20)))
        p = dst / file
        s = p.read_text(encoding="utf8")
        a = s.index(marker, s.index("// Experimental 2n/n"))
        b = s.index("\n        }\n", a) + len("\n        }\n")
        p.write_text(s[:a] + code + s[b:], encoding="utf8")


def prepare(stage, leaf=128):
    dst = OUT / stage
    for fn in (*STEPS, shift, small, sqrt, insert):
        fn(dst)
    specialize(dst, leaf, reuse=stage == "old")
    if stage != "old":
        arena(dst, leaf)
    return build(dst)


if __name__ == "__main__":
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(50000)
    if sys.argv[1:] == ["--stress"]:
        prepare("stress", 2)
    else:
        new = prepare("new")
        old = prepare("old")
        data = dict(cases())
        for lang, a, b in zip(("cpp", "rust"), old, new):
            compare({"old": a, "new": b}, data, OUT / (lang + ".csv"))
