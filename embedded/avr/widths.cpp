#include <avr/pgmspace.h>
#include "vectors.h"
#include "mac.hpp"

namespace razryad {
template <class W, class D>
inline void product(const W* a, const W* b, W* out, size_t n)
{
    for (size_t k = 0; k < 2 * n; ++k) {
        out[k] = W(0);
    }
    for (size_t i = 0; i < n; ++i) {
        D carry = 0;
        for (size_t j = 0; j < n; ++j) {
            const D t = sizeof(W)==2 ? mac16(a[i], b[j], out[i+j], carry) : D(a[i]) * D(b[j]) + D(out[i+j]) + carry;
            out[i + j] = W(t);
            carry = t >> (8 * sizeof(W));
        }
        out[i+n]=W(carry);
    }
}
}

#if WIDTH == 8
using W = uint8_t;
using D = uint16_t;
#elif WIDTH == 16
using W = uint16_t;
using D = uint32_t;
#else
using W = uint32_t;
using D = uint64_t;
#endif
constexpr size_t n = BYTES / sizeof(W);
static W a[n], b[n], out[2*n];
static const uint8_t reps PROGMEM = REPS;

int main() {
    uint8_t error = 0;
    for (size_t i=0; i<sizeof(inputs)/sizeof(inputs[0]); ++i) {
        memcpy_P(a, inputs[i], BYTES);
        memcpy_P(b, inputs[i]+BYTES, BYTES);
        uint8_t count = pgm_read_byte(&reps);
        do {
            razryad::product<W,D>(a,b,out,n);
            asm volatile("" : : "r"(out) : "memory");
        } while (--count);
        if (memcmp_P(out,inputs[i]+2*BYTES,2*BYTES)) ++error;
    }
    asm volatile("mov r22,%0\n\tbreak" : : "r"(error) : "r22");
    for (;;) {}
}
