// Full little-endian products, equal lengths, n=1..512 and leaf>=1.
// Inputs, output (2*n words), and work(n,leaf) scratch words must not overlap.
// See embedded/sim/multi.hpp for the original W16 difference form.
#ifndef RAZRYAD_DESKTOP_HPP
#define RAZRYAD_DESKTOP_HPP

#include "razryad.hpp"
#include <stddef.h>
#include <stdint.h>

namespace razryad::desktop {
namespace detail {

// Limb product, limb and carry sum to at most 2^(2w)-1 = D max.
static_assert(sizeof(uint64_t) == 8, "D must be 64 or 128 bits");

template<class W, class D>
struct limb_traits {
    static constexpr unsigned bits = sizeof(W) * 8;
    static_assert(sizeof(D) * 8 == 2 * bits,
            "D must be the double-width accumulator of W");
};

// Full 2m-word schoolbook product. No scratch needed.
template<class W, class D>
inline void school(const W* a, const W* b, W* out, size_t m)
{
    for (size_t k = 0; k < 2 * m; ++k) {
        out[k] = 0;
    }
    for (size_t i = 0; i < m; ++i) {
        D carry = 0;
        for (size_t j = 0; j < m; ++j) {
            const D t = D(a[i]) * D(b[j]) + D(out[i + j]) + carry;
            out[i + j] = W(t);
            carry = t >> limb_traits<W, D>::bits;
        }
        out[i + m] = W(carry);
    }
}

// Store |x - y| in d (m words). Return true when x < y.
template<class W, class D>
inline bool difference(const W* x, const W* y, W* d, size_t m)
{
    size_t i = m;
    while (i && x[i - 1] == y[i - 1]) {
        --i;
    }
    const bool neg = i && x[i - 1] < y[i - 1];
    if (neg) {
        const W* tmp = x;
        x = y;
        y = tmp;
    }
    D borrow = 0;
    for (size_t j = 0; j < m; ++j) {
        const D yy = D(y[j]) + borrow;
        // x >= y as numbers, so the true difference fits; per-word
        // wraps are exact modulo 2^bits and D truncates to W.
        d[j] = W(D(x[j]) - yy);
        borrow = D(x[j]) < yy;
    }
    return neg;
}

} // namespace detail

// Work estimate: sum of level sizes over the recursion tree, stopping
// where multi stops. Same shape as multi.hpp's multi_work.
inline size_t work(size_t n, size_t leaf)
{
    size_t words = 0;
    for (; n > leaf && (n & 1) == 0; n >>= 1) {
        words += n;
    }
    return words;
}

// Desktop W32/W64 difference-form Karatsuba full product. See the
// file header for the algorithm and the caller contract.
template<class W, class D>
inline void multi(const W* a, const W* b, W* out, size_t n,
        W* scratch, size_t leaf)
{
    static_assert(sizeof(D) * 8 == 2 * sizeof(W) * 8,
            "D must be the double-width accumulator of W");
    if (n <= leaf || (n & 1) != 0) {
        // Stop recursion: leaf or odd length, schoolbook here.
        detail::school<W, D>(a, b, out, n);
        return;
    }
    const size_t h = n >> 1;
    // The output is still free. Stage half differences there before
    // z0, z2 overwrite it.
    const bool sa = detail::difference<W, D>(a + h, a, out, h);
    const bool sb = detail::difference<W, D>(b, b + h, out + h, h);
    const bool negative = sa != sb;
    // Keep only the difference product alive while both outer
    // products run; all three children share scratch[n..2n).
    multi<W, D>(out, out + h, scratch, h, scratch + n, leaf);
    multi<W, D>(a, b, out, h, scratch + n, leaf);
    multi<W, D>(a + h, b + h, out + n, h, scratch + n, leaf);

    // Middle = z0 + z2 + (aH-aL)*(bL-bH) over n words. For
    // subtraction, complement all n words and add one, then remove
    // the extra base^n from the carry. Carry fixed point: three
    // limbs plus carry <= 3*(2^bits-1)+2 < 2^(bits+2), so the carry
    // stays <= 2 and every sum fits in D.
    constexpr unsigned bits = detail::limb_traits<W, D>::bits;
    D carry = D(negative);
    const W mask = negative ? W(~W(0)) : W(0);
    for (size_t j = 0; j < n; ++j) {
        const D t = D(out[j]) + D(out[n + j])
                + D(scratch[j] ^ mask) + carry;
        scratch[j] = W(t);
        carry = t >> bits;
    }
    const D top = carry - D(negative);
    // Add the middle term in place at word offset h (over the dead
    // upper half of z0 and the lower half of z2), carrying up.
    carry = 0;
    for (size_t j = 0; j < n; ++j) {
        const D t = D(out[h + j]) + D(scratch[j]) + carry;
        out[h + j] = W(t);
        carry = t >> bits;
    }
    // Fold the middle's top word (position h+n) into the carry chain
    // over the remaining z2 words.
    carry += top;
    for (size_t j = h + n; carry && j < 2 * n; ++j) {
        const D t = D(out[j]) + carry;
        out[j] = W(t);
        carry = t >> bits;
    }
}

// Exact opt-in for equal, nonempty magnitudes. No padding or silent fallback.
inline BigUint mul32(const BigUint& a, const BigUint& b, size_t leaf) {
    const auto n = a.words().size();
    if (!leaf || !n || n != b.words().size() || n > 512)
        throw std::invalid_argument("unsupported Karatsuba shape");
    std::vector<uint32_t> v(2*n), scratch(work(n,leaf));
    multi<uint32_t,uint64_t>(a.words().data(),b.words().data(),v.data(),n,scratch.data(),leaf);
    return BigUint::from_words(std::move(v));
}

#ifdef __SIZEOF_INT128__
inline BigUint mul64(const BigUint& a, const BigUint& b, size_t leaf) {
    const auto n = a.words().size();
    if (!leaf || !n || n%2 || n != b.words().size() || n > 512)
        throw std::invalid_argument("unsupported Karatsuba shape");
    const auto pack=[](const BigUint& x) {
        const auto& v=x.words();
        std::vector<uint64_t> out(v.size()/2);
        for(size_t i=0;i<out.size();++i) out[i]=v[2*i]|(uint64_t(v[2*i+1])<<32);
        return out;
    };
    std::vector<uint64_t> w(n), scratch(work(n/2,leaf));
    multi<uint64_t,unsigned __int128>(pack(a).data(),pack(b).data(),w.data(),n/2,scratch.data(),leaf);
    std::vector<uint32_t> v(2*n);
    for(size_t i=0;i<n;++i){v[2*i]=uint32_t(w[i]);v[2*i+1]=uint32_t(w[i]>>32);}
    return BigUint::from_words(std::move(v));
}
#endif
} // namespace razryad::desktop

#endif // RAZRYAD_DESKTOP_HPP