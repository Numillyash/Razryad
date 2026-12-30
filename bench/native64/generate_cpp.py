"""Generate an isolated desktop W64 variant of the pinned C++ code."""
import re


def generate(root, out):
    dst = out/"cpp"
    dst.mkdir(parents=True, exist_ok=True)
    s = (root/"cpp/razryad.hpp").read_text(encoding="utf-8")
    # Keep public indices and the 32-bit Fibonacci scan unchanged.
    lines = []
    for line in s.splitlines():
        if not any(token in line for token in (
            "rootrem(std::", "binomial(std::", "fibonacci(std::", "pow(std::",
            "shl(std::uint32_t", "shr(std::uint32_t", "std::uint32_t exp =",
            "for (std::uint32_t i =", "for (std::uint32_t mask =")):
            line = line.replace("std::uint64_t", "__uint128_t").replace(
                "std::uint32_t", "std::uint64_t")
            line = re.sub(r"\b32\b", "64", line)
            line = re.sub(r"\b31\b", "63", line)
        lines.append(line)
    s = "\n".join(lines)+"\n"
    s = s.replace("0x80000000u", "0x8000000000000000ULL").replace(
        "0xFFFFFFFFu", "0xFFFFFFFFFFFFFFFFULL")
    s = s.replace("__builtin_ctz(", "__builtin_ctzll(")
    s = s.replace("2ULL * out", "__uint128_t(2) * out")
    s = s.replace("(len - 2) * 16", "(len - 2) * 32").replace(
        "len == 1 ? 64 : 64", "len == 1 ? 64 : 128")
    # GCD still switches to std::gcd only at 64 bits, not 128.
    s = s.replace("a.size() > 2 || b.size() > 2", "a.size() > 1 || b.size() > 1")
    a = s.index("        if (a.size() <= 2)")
    b = s.index("        buf_shl(a,",a)
    s = s[:a]+"        if (a.size() == 1) a[0] = std::gcd(a[0], b[0]);\n"+s[b:]
    s = re.sub(r"    static __uint128_t buf_to_u64.*\n", "", s)
    s = re.sub(r"inline __uint128_t BigInt::buf_to_u64[^}]+}\n", "", s)
    (dst/"razryad.hpp").write_text(s,encoding="utf-8")
    replay = (root/"cpp/replay.cpp").read_text(encoding="utf-8")
    (dst/"replay.cpp").write_text(replay.replace("vector<std::uint32_t>",
                                               "vector<std::uint64_t>"),encoding="utf-8")
