// bounds.cpp — RZ-Q168: public API bound tests, standalone.
// Build: g++ -O3 -std=c++17 [-DNDEBUG] -I<razryad dir> bounds.cpp -o bounds
// Run: ./bounds   (exit 0 = all pass). Explicit checks, no assert(): fails
// loudly under -DNDEBUG too. Inputs stay bounded: no huge non-zero shl,
// no 2^huge pow, no binomial with large k.
#include "razryad.hpp"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>

using razryad::BigInt;
static constexpr std::uint32_t U = 0xFFFFFFFFu; // UINT32_MAX
static int g_pass = 0, g_fail = 0;

static BigInt P(const char* d) {
    auto o = BigInt::parse(d);
    if (!o) { std::fprintf(stderr, "FATAL parse %s\n", d); std::exit(2); }
    return *o;
}
static std::string s(const BigInt& x) { return x.to_string(); }
static void eq(const BigInt& got, const std::string& want, const char* what) {
    const std::string g = s(got);
    if (g == want) ++g_pass;
    else { ++g_fail;
        std::fprintf(stderr, "FAIL %s: got [%s] want [%s]\n",
                     what, g.c_str(), want.c_str()); }
}
static void eqs(const std::string& got, const std::string& want,
                const char* what) {
    if (got == want) ++g_pass;
    else { ++g_fail; std::fprintf(stderr, "FAIL %s: got [%s] want [%s]\n",
                                  what, got.c_str(), want.c_str()); }
}
template<class F>
static void dom(const char* what, F f) { // must throw std::domain_error
    try { f(); ++g_fail;
        std::fprintf(stderr, "FAIL %s: no domain_error\n", what); }
    catch (const std::domain_error&) { ++g_pass; }
    catch (const std::exception& e) { ++g_fail;
        std::fprintf(stderr, "FAIL %s: %s\n", what, e.what()); }
}
static BigInt one() { return P("1"); }
static BigInt pow2(unsigned k) { return one().shl(k); }

int main() {
    // A: right shifts by UINT32_MAX (floor semantics).
    eq(P("7").shr(U), "0", "shr U pos");
    eq(P("-7").shr(U), "-1", "shr U neg");
    eq(P("0").shr(U), "0", "shr U zero");
    // B: huge left shifts only observable on zero (no unbounded alloc).
    eq(P("0").shl(U), "0", "shl U zero");
    eq(P("0").shl(100000), "0", "shl 100000 zero");
    eq(P("-0").shl(U), "0", "shl U signed zero");
    eqs(s(P("-0")), "0", "canonical -0 output");
    // C: negative rounding (floor) and carry/borrow chains.
    eq(P("-1").shr(1), "-1", "floor -1>>1");
    eq(P("-3").shr(1), "-2", "floor -3>>1");
    eq(P("-7").shr(2), "-2", "floor -7>>2");
    eq(P("-8").shr(2), "-2", "floor -8>>2 exact");
    // -(2^192-1) >> 64 == -2^128: all-ones carry chain across two words.
    eq(P("0").add(pow2(192)).sub(one()).neg().shr(64),
       "-" + s(pow2(128)), "neg shr carry chain");
    // (2^64-1) + 1 == 2^64: word carry out.
    eq(pow2(64).sub(one()).add(one()), s(pow2(64)), "add word carry");
    // ~(2^64-1) == -2^64: bit_not magnitude carry into a new word.
    eq(pow2(64).sub(one()).bit_not(), "-" + s(pow2(64)), "bit_not carry");
    // 2^64 - (2^64-1) == 1: borrow across words.
    eq(pow2(64).sub(pow2(64).sub(one())), "1", "sub borrow");
    // D: domain errors and the factorial bound (limit 10000).
    dom("rootrem degree 0", [] { P("7").rootrem(0); });
    dom("rootrem even degree of negative", [] { P("-7").rootrem(2); });
    dom("sqrtrem of negative", [] { P("-7").sqrtrem(); });
    dom("divrem by zero", [] { P("7").divrem(P("0")); });
    dom("factorial 10001", [] { BigInt::factorial(10001); });
    try { BigInt::factorial(10000); ++g_pass; }
    catch (...) { ++g_fail; std::fprintf(stderr, "FAIL factorial 10000\n"); }
    // E: odd/even huge root degrees on small magnitudes.
    { auto [r, m] = P("7").rootrem(U); eq(r, "1", "root U 7q");
      eq(m, "6", "root U 7r"); }
    { auto [r, m] = P("-7").rootrem(U); eq(r, "-1", "root U -7q");
      eq(m, "-6", "root U -7r"); }
    dom("rootrem U-1 (even) of negative", [] { P("-7").rootrem(U - 1); });
    { auto [r, m] = P("7").rootrem(30); eq(r, "1", "root 30 7q");
      eq(m, "6", "root 30 7r"); }
    { auto [r, m] = P("7").rootrem(31); eq(r, "1", "root 31 7q");
      eq(m, "6", "root 31 7r"); }
    { auto [r, m] = P("1").rootrem(U); eq(r, "1", "root U 1q");
      eq(m, "0", "root U 1r"); }
    { auto [r, m] = P("0").rootrem(U); eq(r, "0", "root U 0q");
      eq(m, "0", "root U 0r"); }
    // F: binomial with UINT32_MAX n and k = 0,1,2, plus symmetry, k>n.
    eq(BigInt::binomial(U, 0), "1", "binom U 0");
    eq(BigInt::binomial(U, 1), "4294967295", "binom U 1");
    eq(BigInt::binomial(U, 2), "9223372030412324865", "binom U 2");
    eq(BigInt::binomial(1000, 2), "499500", "binom 1000 2");
    eqs(s(BigInt::binomial(1000, 998)), s(BigInt::binomial(1000, 2)),
        "binom 1000 sym");
    eq(BigInt::binomial(100, 3), "161700", "binom 100 3");
    eqs(s(BigInt::binomial(100, 97)), s(BigInt::binomial(100, 3)),
        "binom 100 sym");
    eq(BigInt::binomial(10, U), "0", "binom k>n");
    eq(BigInt::binomial(U, U - 0), "1", "binom symmetric U-0");
    eq(BigInt::binomial(U, U - 1), "4294967295", "binom symmetric U-1");
    eq(BigInt::binomial(U, U - 2), "9223372030412324865", "binom symmetric U-2");
    // G: signed zero and huge exponents only on unit/zero bases.
    eq(P("0").pow(U), "0", "pow U zero");
    eq(P("0").pow(0), "1", "pow 0 zero^0");
    eq(P("1").pow(U), "1", "pow U one");
    eq(P("-1").pow(U), "-1", "pow U neg one odd");
    eq(P("-1").pow(U - 1), "1", "pow U-1 neg one even");
    eq(P("-1").pow(0), "1", "pow 0 neg one");
    eq(P("-0").pow(U), "0", "pow U signed zero");
    std::printf("bounds.cpp: pass=%d fail=%d\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}