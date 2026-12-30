// kara.hpp - freestanding one-level Karatsuba W16 multiply
// (RZ-Q137). C++11, only <stdint.h> and <stddef.h>. No heap, no STL,
// no division, no recursion. Global namespace, as specified.
//
// kara(a, b, out, n, scratch) computes the full 2n-word little-endian
// product of two n-word (uint16_t, little-endian) operands.
// Caller contract: n is even and n >= 8; scratch provides 6*n words.
// out must not alias a or b (scratch must not alias them either).
//
// One split: a = aH*2^(16h) + aL, b = bH*2^(16h) + bL with h = n/2.
// Half sums sA = aH + aL and sB = bH + bL (each h+1 words, the extra
// word holding the carry) feed two h-by-h products and one (h+1)-by-(h+1) product
//   P1 = aH*bH, P2 = aL*bL, P3 = sA*sB,
// and the middle term is mid = P3 - P1 - P2 >= 0 (it equals
// aH*bL + aL*bH and is below 2^(32h+1), so it fits in 2h+1 words).
// The result is recombined as P2 + mid*2^(16h) + P1*2^(32h) with one
// unsigned carry chain over 2n words. Every intermediate is bounded,
// so there is no overflow and no UB. All-ones operands are handled:
// the half sums produce carry word 1, and the recombination chain is
// exact.
#ifndef RAZRYAD_EMBEDDED_KARA_HPP
#define RAZRYAD_EMBEDDED_KARA_HPP

#include <stddef.h>
#include <stdint.h>

// A product plus one word and the previous carry is at most 2^32-1.
static inline void kara_school(const uint16_t* a, const uint16_t* b,
        uint16_t* out, size_t h)
{
    for (size_t k = 0; k < 2 * h; ++k) {
        out[k] = 0;
    }
    for (size_t i = 0; i < h; ++i) {
        uint32_t carry = 0;
        for (size_t j = 0; j < h; ++j) {
            const uint32_t t = uint32_t(a[i]) * uint32_t(b[j])
                    + uint32_t(out[i + j]) + carry;
            out[i + j] = uint16_t(t);
            carry = t >> 16;
        }
        out[i+h] = uint16_t(carry);
    }
}

// One-level Karatsuba W16 multiply. See the file header for the
// algorithm and the caller contract (n even, n >= 8, 6*n scratch).
inline void kara(const uint16_t* a, const uint16_t* b, uint16_t* out,
        size_t n, uint16_t* scratch)
{
    const size_t h = n >> 1; // n is even; no division operator
    // Scratch layout (6n = 12h words; 8h + 4 <= 12h for h >= 1, and
    // n >= 8 gives h >= 4). Regions are disjoint, and P3's zero-fill
    // cannot touch the sA/sB operands it multiplies.
    //   [0, 2h)        P1 = aH*bH
    //   [2h, 4h)       P2 = aL*bL
    //   [4h, 5h+1)     sA = aH + aL (h+1 words, carry word last)
    //   [5h+1, 6h+2)   sB = bH + bL (h+1 words, carry word last)
    //   [6h+2, 8h+4)   P3 = sA*sB (2h+2 words), then mid = P3-P1-P2
    uint16_t* P1 = scratch;
    uint16_t* P2 = scratch + 2 * h;
    uint16_t* sA = scratch + 4 * h;
    uint16_t* sB = scratch + 5 * h + 1;
    uint16_t* P3 = scratch + 6 * h + 2;

    const uint16_t* aL = a;
    const uint16_t* aH = a + h;
    const uint16_t* bL = b;
    const uint16_t* bH = b + h;

    // Half sums with a carry word each.
    uint32_t carry = 0;
    for (size_t j = 0; j < h; ++j) {
        const uint32_t t = uint32_t(aL[j]) + uint32_t(aH[j]) + carry;
        sA[j] = uint16_t(t);
        carry = t >> 16;
    }
    sA[h] = uint16_t(carry);
    carry = 0;
    for (size_t j = 0; j < h; ++j) {
        const uint32_t t = uint32_t(bL[j]) + uint32_t(bH[j]) + carry;
        sB[j] = uint16_t(t);
        carry = t >> 16;
    }
    sB[h] = uint16_t(carry);

    // Three schoolbook products.
    kara_school(aH, bH, P1, h);
    kara_school(aL, bL, P2, h);
    kara_school(sA, sB, P3, h + 1); // 2h+2 words

    // mid = P3 - P1 - P2, in place on P3. mid equals aH*bL + aL*bH,
    // hence nonnegative and below 2^(32h+1); neither borrow chain can
    // escape the top word of P3.
    uint32_t borrow = 0;
    for (size_t j = 0; j < 2 * h; ++j) {
        const uint32_t y = uint32_t(P1[j]) + borrow;
        const uint32_t x = uint32_t(P3[j]);
        P3[j] = uint16_t(x - y);
        borrow = (x < y) ? 1u : 0u;
    }
    for (size_t j = 2 * h; j < 2 * h + 2 && borrow != 0; ++j) {
        const uint32_t x = uint32_t(P3[j]);
        P3[j] = uint16_t(x - 1u);
        borrow = (x < 1u) ? 1u : 0u;
    }
    borrow = 0;
    for (size_t j = 0; j < 2 * h; ++j) {
        const uint32_t y = uint32_t(P2[j]) + borrow;
        const uint32_t x = uint32_t(P3[j]);
        P3[j] = uint16_t(x - y);
        borrow = (x < y) ? 1u : 0u;
    }
    for (size_t j = 2 * h; j < 2 * h + 2 && borrow != 0; ++j) {
        const uint32_t x = uint32_t(P3[j]);
        P3[j] = uint16_t(x - 1u);
        borrow = (x < 1u) ? 1u : 0u;
    }
    // mid now occupies P3[0..2h]; P3[2h+1] is zero.

    // Recombine: out = P2 + mid*2^(16h) + P1*2^(32h) in one carry
    // chain over 2n = 4h words. Word k collects P2[k] (k < 2h),
    // mid[k-h] (h <= k <= 3h) and P1[k-2h] (k >= 2h); the sum of at
    // most three words plus carry fits in uint32_t, and the final
    // carry is zero because the product fits in 4h words.
    uint32_t rc = 0;
    for (size_t k = 0; k < 2 * n; ++k) {
        uint32_t t = rc;
        if (k < 2 * h) {
            t += uint32_t(P2[k]);
        }
        if (k >= h && k <= 3 * h) {
            t += uint32_t(P3[k - h]);
        }
        if (k >= 2 * h) {
            t += uint32_t(P1[k - 2 * h]);
        }
        out[k] = uint16_t(t);
        rc = t >> 16;
    }
}

#endif // RAZRYAD_EMBEDDED_KARA_HPP
