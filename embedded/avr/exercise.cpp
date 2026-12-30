#include "../fixed.hpp"

using F = razryad::Fixed<WORDS>;
static F a, b, q, r;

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
    return 0;
}
