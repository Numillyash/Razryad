"""Separate common words from tails and subtract without copying the RHS."""
import operator
from pair_ops import prepare, roots, binom, decimal, fib, factorial, experiment, SRC


def insert(dst):
    for file, name, start, end in (
        ("cpp/razryad.hpp", "sums.hpp", "inline std::vector<std::uint64_t> add(", "\n}"),
        ("rust/src/words.rs", "sums.rs", "pub fn add(", "\n}"),
    ):
        p = dst / file
        s = p.read_text(encoding="utf-8")
        a = s.index(start)
        b = s.index(end, s.index("// Requires a >= b.", a)) + len(end)
        p.write_text(s[:a] + (SRC / name).read_text(encoding="utf-8").rstrip() + s[b:], encoding="utf-8")

    # Reuse the original sign/magnitude decision tree in a private helper.
    p = dst / "cpp/razryad.hpp"
    s = p.read_text(encoding="utf-8")
    a = s.index("    BigInt add(const BigInt& other) const")
    b = s.index("    BigInt sub(", a)
    c = s.index("    BigInt neg(", b)
    body = s[s.index("    {", a):b].replace("other.sign_", "rhs_sign")
    api = """    BigInt add(const BigInt& other) const
    {
        return add_signed(other, other.sign_);
    }

    BigInt sub(const BigInt& other) const
    {
        return add_signed(other, other.mag_.is_zero() ? 1 : -other.sign_);
    }

private:
    BigInt add_signed(const BigInt& other, int rhs_sign) const
"""
    p.write_text(s[:a] + api + body + "public:\n" + s[c:], encoding="utf-8")

    p = dst / "rust/src/lib.rs"
    s = p.read_text(encoding="utf-8")
    a = s.rindex("    pub fn add(&self, other: &Self) -> Self {")
    b = s.index("    pub fn sub(", a)
    c = s.index("    pub fn neg(", b)
    body = s[s.index("\n", a):b].replace("other.sign", "rhs_sign")
    api = """    pub fn add(&self, other: &Self) -> Self {
        self.add_signed(other, other.sign)
    }

    pub fn sub(&self, other: &Self) -> Self {
        self.add_signed(other, if other.mag.is_zero() { 1 } else { -other.sign })
    }

    fn add_signed(&self, other: &Self, rhs_sign: i8) -> Self {"""
    p.write_text(s[:a] + api + body + s[c:], encoding="utf-8")


STEPS = (prepare, roots, binom, decimal, fib, factorial, insert)
OPS = dict(add=operator.add, sub=operator.sub)

if __name__ == "__main__":
    experiment("r163", STEPS, OPS, 163)
