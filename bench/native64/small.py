"""Bounded native binomial: retain the original sieve and fallback above 120."""
import math
from pathlib import Path
import sys
import subprocess as sp
from shifts import STEPS, insert as shift
from pair_ops import ROOT, EXT, build, compare


def insert(dst):
    for file, marker, snippet in (
        ("cpp/razryad.hpp", "        k = std::min(k, n-k);", """
        // Before division: i*C(n-k+i,i) <= 60*2^120 < 2^126.
        if (n <= 120) {
            __uint128_t acc = 1;
            for (std::uint32_t i = 1; i <= k; ++i) {
                acc = acc * (n - k + i) / i;
            }
            return from_biguint(BigUint::from_words({
                std::uint64_t(acc), std::uint64_t(acc >> 64)}));
        }"""),
        ("rust/src/lib.rs", "        let k = k.min(n - k);", """
        // Before division: i*C(n-k+i,i) <= 60*2^120 < 2^126.
        if n <= 120 {
            let mut acc = 1u128;
            for i in 1..=k {
                acc = acc * u128::from(n - k + i) / u128::from(i);
            }
            return Self::from_magnitude(BigUint::from_words(vec![
                acc as u64, (acc >> 64) as u64,
            ]));
        }"""),
    ):
        p = dst / file
        s = p.read_text(encoding="utf-8")
        if s.count(marker) != 1:
            raise ValueError(f"unexpected binomial: {file}")
        p.write_text(s.replace(marker, marker + snippet), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        dst = Path(sys.argv[1]).resolve()
        if not dst.is_relative_to((ROOT / "build").resolve()):
            raise ValueError("use a generated profile")
        insert(dst)
    else:
        dst = ROOT / "build/r169" / ("win" if EXT else "linux")
        for stage in ("old", "new"):
            for fn in (*STEPS, shift):
                fn(dst / stage)
        insert(dst / "new")
        before = build(dst / "old")
        after = build(dst / "new")
        data = {("binom", n, f"k{k}"): [(f"0 0 {n} {k}", str(math.comb(n, k)))]
                for n in (10, 50, 67, 68, 100, 119, 120, 121, 127, 128, 1000)
                for k in (0, 2, n // 2)}
        for lang, a, b in zip(("cpp", "rs"), before, after):
            compare({"old": a, "new": b}, data, dst / (lang + ".csv"))
        new = dst / "new"
        sp.run([sys.executable, "-B", Path(__file__).with_name("check_binom.py"),
                new / ("replay" + EXT), new / "target/release/examples" / ("replay" + EXT)],
               check=True)
