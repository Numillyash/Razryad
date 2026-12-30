#include "../fixed.hpp"

using F = razryad::Fixed<WORDS>;
static F a, b, q, r;
#if WORDS == 8
static F work[3];
#endif

extern "C" uint8_t exercise(const uint16_t* w) {
    if (!a.load(w, WORDS, true) || !b.load(w, 1, false)) return 1;
    if (a.mul(b, q, r)) return 2;
    for (size_t i = 0; i < WORDS; ++i) if (q.word(i)) return 2;
    if (!a.divrem(b, q, r) || !q.negative() || r.negative() || r.word(0) != 1) return 3;
    for (size_t i = 1; i < WORDS; ++i) if (r.word(i)) return 3;
    if (!q.mul(b, r, a) || !r.negative()) return 4;
    if (!r.sub(b, a) || a.word(0) != 7 || !a.negative()) return 5;
    if (!a.add(b, q) || q.compare(r) != 0) return 6;
    for (size_t i = 0; i < WORDS; ++i)
        if (q.word(i) != w[i] + (i == 0)) return 7;
#if WORDS == 8
    if (!a.load(w,1,true) || !a.shr(1,q) || !q.negative() || q.word(0)!=2) return 8;
    if (!b.shl(2,r) || !r.gcd(b,q,a) || q.word(0)!=3) return 9;
    if (!r.lcm(b,q,work) || q.word(0)!=12) return 10;
    if (!b.pow(4,q,work) || q.word(0)!=81) return 11;
    if (!q.rootrem(3,r,a,work) || r.word(0)!=4 || a.word(0)!=17) return 12;
    if (!r.bit_xor(b,a) || a.word(0)!=7 || !a.bit_not(q) || !q.negative() || q.word(0)!=8) return 13;
    if (!a.bit_and(b,q) || q.word(0)!=3 || !q.bit_or(r,a) || a.word(0)!=7) return 14;
#endif
    return 0;
}
