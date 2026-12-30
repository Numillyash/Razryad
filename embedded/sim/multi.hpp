// Research kernel: W16 magnitudes, little-endian. n is a power of two,
// 8..1024; leaf >= 4. Inputs, 2*n output and scratch must be disjoint.
#pragma once
#include "kara.hpp"

inline size_t multi_work(size_t n, size_t leaf) {
    size_t words = 0;
    for (; n > leaf; n >>= 1) words += n;
    return words;
}

namespace rz_detail {
// Store |x-y|. Return true when x < y.
inline bool difference(const uint16_t* x, const uint16_t* y, uint16_t* d, size_t h) {
    size_t i = h;
    while (i && x[i-1] == y[i-1]) --i;
    const bool neg = i && x[i-1] < y[i-1];
    if (neg) { const uint16_t* tmp = x; x = y; y = tmp; }
    uint32_t borrow = 0;
    for (size_t j = 0; j < h; ++j) {
        const uint32_t yy = uint32_t(y[j]) + borrow;
        d[j] = uint16_t(uint32_t(x[j]) - yy);
        borrow = x[j] < yy;
    }
    return neg;
}
}

inline void multi(const uint16_t* a, const uint16_t* b, uint16_t* out,
                  size_t n, uint16_t* scratch, size_t leaf) {
    if (n <= leaf) {
        kara_school(a,b,out,n);
        return;
    }
    const size_t h = n >> 1;
    // The output is still free. Stage half differences there before z0,z2.
    const bool sa = rz_detail::difference(a+h,a,out,h);
    const bool sb = rz_detail::difference(b,b+h,out+h,h);
    const bool negative = sa != sb;
    // Keep only the difference product alive while both outer products run.
    multi(out,out+h,scratch,h,scratch+n,leaf);
    multi(a,b,out,h,scratch+n,leaf);
    multi(a+h,b+h,out+n,h,scratch+n,leaf);

    // Middle = z0 + z2 + (aH-aL)*(bL-bH). For subtraction, complement
    // all n words and add one, then remove the extra base^n from the carry.
    uint32_t carry = negative;
    const uint16_t mask = negative ? 0xffffu : 0;
    for (size_t j=0; j<n; ++j) {
        const uint32_t t = uint32_t(out[j]) + out[n+j] + (scratch[j]^mask) + carry;
        scratch[j] = uint16_t(t);
        carry = t >> 16;
    }
    const uint32_t top = carry - unsigned(negative);
    carry = 0;
    for (size_t j=0; j<n; ++j) {
        const uint32_t t = uint32_t(out[h+j]) + scratch[j] + carry;
        out[h+j] = uint16_t(t);
        carry = t >> 16;
    }
    carry += top;
    for (size_t j=h+n; carry && j<2*n; ++j) {
        const uint32_t t = uint32_t(out[j]) + carry;
        out[j] = uint16_t(t);
        carry = t >> 16;
    }
}
