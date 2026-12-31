import operator
from pair_ops import experiment, SRC
from sums import STEPS as SUM_STEPS


def insert(dst):
    for file, name, end in (
        ("cpp/razryad.hpp", "bits.hpp", "} // namespace razryad"),
        ("rust/src/lib.rs", "bits.rs", "    fn buf_ctz("),
    ):
        p = dst / file
        s = p.read_text(encoding="utf-8")
        s = s.replace('    static std::vector<std::uint64_t> bit_ext(const BigInt& x, size_t nw);\n', '')
        a = s.index("// Sign-extended two's-complement words")
        a = s.rindex("\n", 0, a) + 1
        b = s.index(end, a)
        p.write_text(s[:a] + (SRC / name).read_text(encoding="utf-8") + "\n" + s[b:], encoding="utf-8")


STEPS = SUM_STEPS + (insert,)
OPS = dict(bit_and=operator.and_, bit_or=operator.or_, bit_xor=operator.xor)

if __name__ == "__main__":
    experiment("r164", STEPS, OPS, 162)
