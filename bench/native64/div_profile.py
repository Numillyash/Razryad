"""Specialize the generated W64 profile; compare signed Euclidean division."""
from pathlib import Path
import random
import sys

from paired import groups
from sqrt_profile import STEPS, shift, small, insert as sqrt, ROOT, build, compare, EXT


def insert(dst):
    for file, start, end, body in (
        ("cpp/razryad.hpp", "        const auto [q0, r0] = BigUint::divrem", "        return {q, r};",
         """        auto [q0, r0] = BigUint::divrem(mag_, other.mag_);
        if (sign_ < 0 && !r0.is_zero()) {
            r0 = other.mag_.sub(r0);
            q0 = q0.add(BigUint::from_words({1}));
        }
        BigInt q = from_biguint(std::move(q0));
        if (!q.mag_.is_zero() && sign_ != other.sign_) q.sign_ = -1;
        return {std::move(q), std::move(r0)};"""),
        ("rust/src/lib.rs", "        let qmag = if adjust {", "        let q_negative =",
         """        let mut qmag = q0;
        if adjust {
            // Carry may consume every word, including an empty quotient.
            let mut carry = true;
            for word in &mut qmag.words {
                (*word, carry) = word.overflowing_add(1);
                if !carry { break; }
            }
            if carry { qmag.words.push(1); }
        }
        let q_negative ="""),
        ("cpp/razryad.hpp", "        const auto high=u[j+n]", "low=u[j+n-1];",
         """        const auto high=u[j+n], low=u[j+n-1];
        // Window < divisor: leave the pre-zeroed quotient digit alone.
        if (high == 0 && low < top) continue;"""),
        ("rust/src/words.rs", "        let low = ua[j + n - 1];", "let low = ua[j + n - 1];",
         """        let low = ua[j + n - 1];
        // No subtraction and no quotient write for a proven zero digit.
        if high == 0 && low < top { continue; }"""),
    ):
        p = dst / file
        s = p.read_text(encoding="utf8")
        if s.count(start) != 1:
            raise ValueError((file, start))
        a = s.index(start)
        b = s.index(end, a) + len(end)
        p.write_text(s[:a] + body + s[b:], encoding="utf8")


def cases():
    rng = random.Random(175)
    for bits in (256, 2048, 8192):
        for kind in ("dense", "sparse", "negative", "equal", "word", "short"):
            rows = []
            for _ in range(16):
                def draw(n):
                    return (1 << (n-1)) | rng.getrandbits(n-1)
                b = draw({"equal": bits, "word": 63, "short": bits-64}.get(kind, bits//2))
                a = draw(bits)
                if kind == "sparse":
                    a = (b << (bits//2)) + rng.randrange(b)
                if kind == "negative":
                    a = -a
                q, r = divmod(a, b)
                rows.append((f"{a} {b} 0 0", f"{q} {r}"))
            yield ("divrem", bits, kind), rows


if __name__ == "__main__":
    if len(sys.argv) == 2:
        dst = Path(sys.argv[1]).resolve()
        if not dst.is_relative_to((ROOT / "build").resolve()):
            raise ValueError("use a generated profile")
        insert(dst)
    else:
        out = ROOT / "build/r175" / ("win" if EXT else "linux")
        for stage in ("old", "new"):
            for fn in (*STEPS, shift, small, sqrt):
                fn(out / stage)
        insert(out / "new")
        before = build(out / "old")
        after = build(out / "new")
        for lang, a, b in zip(("cpp", "rust"), before, after):
            compare({"old": a, "new": b}, dict(cases()), out / (lang + ".csv"))
        for lang, name in (("cpp", "cpp_timer"), ("rust", "rs_timer")):
            compare({s: out / s / (name + EXT) for s in ("old", "new")},
                    {k: v for k, v in groups() if k[0] in ("sqrtrem", "rootrem", "lcm")
                     and k[1] >= 2048}, out / (lang + "-impact.csv"))
