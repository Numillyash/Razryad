// fixed.hpp - freestanding fixed-capacity signed-magnitude arithmetic
// (RZ-Q135). C++11, no heap, no STL, no exceptions, no recursion. Only
// <stdint.h> and <stddef.h>. Words are uint16_t, least-significant word
// first. Zero is canonical: all words zero and the sign flag false.
//
// Capacity: 1 <= N <= 256 (static_assert). Targets AVR's 16-bit int:
// every product/sum intermediate fits in uint32_t; no uint64_t is used.
//
// Failure contract: a false return never modifies the output slots
// (out, q, r); the mul scratch slot is unspecified on failure. Outputs
// must not alias this, the second operand, or each other; aliasing is
// rejected with false. There are no N-sized locals: all N-word storage
// is either the object itself or caller-provided references.
#ifndef RAZRYAD_EMBEDDED_FIXED_HPP
#define RAZRYAD_EMBEDDED_FIXED_HPP

#include "mac.hpp"
#include <stddef.h>
#include <stdint.h>

namespace razryad {

template <size_t N>
class Fixed {
    static_assert(N >= 1 && N <= 256,
            "Fixed capacity must be in 1..256");

public:
    // Default: canonical zero.
    Fixed() : neg_(false)
    {
        for (size_t i = 0; i < N; ++i) {
            w_[i] = 0;
        }
    }

    bool negative() const { return neg_; }

    // Out-of-range indices read as zero rather than invoking UB.
    uint16_t (word)(size_t i) const { return i < N ? w_[i] : 0; }

    // Arduino defines word(...) as a macro. Use limb() in sketches.
    uint16_t limb(size_t i) const { return (word)(i); }

    // Loads len little-endian words. len > N fails (object unchanged).
    // len == 0 loads zero (words may be NULL). A zero magnitude is
    // stored with sign false (canonical zero), whatever the negative
    // argument says.
    bool load(const uint16_t* words, size_t len, bool negative)
    {
        if (len > N) {
            return false;
        }
        if (len == 0) {
            set_zero();
            return true;
        }
        if (words == nullptr) {
            return false;
        }
        for (size_t i = 0; i < len; ++i) {
            w_[i] = words[i];
        }
        for (size_t i = len; i < N; ++i) {
            w_[i] = 0;
        }
        neg_ = negative && !is_zero();
        return true;
    }

    // -1, 0 or 1. Zero compares equal regardless of sign.
    int compare(const Fixed& b) const
    {
        if (neg_ != b.neg_) {
            return neg_ ? -1 : 1;
        }
        const int m = cmp_mag(*this, b);
        if (m == 0) {
            return 0;
        }
        return neg_ ? -m : m;
    }

    // a + b. Fails (out unchanged) only when same-sign magnitude
    // addition carries past word N-1.
    bool add(const Fixed& b, Fixed& out) const
    {
        return add_sub(b, out, false);
    }

    // a - b. Fails (out unchanged) only on the effective same-sign
    // magnitude-addition overflow path.
    bool sub(const Fixed& b, Fixed& out) const
    {
        return add_sub(b, out, true);
    }

    // Stage the product in scratch; publish only if every word fits.
    bool mul(const Fixed& b, Fixed& out, Fixed& scratch) const
    {
        if (&out == this || &out == &b || &scratch == this ||
                &scratch == &b || &scratch == &out) return false;
        scratch.set_zero();
        size_t used = N;
        while (used && !b.w_[used-1]) --used;
        for (size_t i = 0; i < N; ++i) {
            const uint16_t x = w_[i];
            if (!x) continue;
            if (used > N-i) return false;
            uint32_t carry = 0;
            for (size_t j = 0; j < used; ++j) {
                const uint32_t t = mac16(x,b.w_[j],scratch.w_[i+j],uint16_t(carry));
                scratch.w_[i+j] = uint16_t(t);
                carry = t >> 16;
            }
            if (carry) {
                if (i+used == N) return false;
                scratch.w_[i+used] = uint16_t(carry);
            }
        }
        out = scratch;
        out.neg_ = neg_ != b.neg_ && !out.is_zero();
        return true;
    }

    // Euclidean division with a nonnegative remainder: a == q*b + r,
    // 0 <= r < |b|. q and r must differ from each other, from this and
    // from b. Fails (outputs unchanged) when b is zero or on aliasing.
    // Restoring long division, most-significant bit first; the final
    // signed adjustment makes the remainder nonnegative.
    bool divrem(const Fixed& b, Fixed& q, Fixed& r) const
    {
        if (b.is_zero()) {
            return false;
        }
        if (&q == &r || &q == this || &r == this
                || &q == &b || &r == &b) {
            return false;
        }
        if (is_zero()) {
            q.set_zero();
            r.set_zero();
            return true;
        }
        q.set_zero();
        r.set_zero();
        // Each partial remainder fits: it cannot exceed the dividend prefix.
        for (size_t bit = 16*N; bit-- > 0;) {
            uint16_t carry = (w_[bit/16] >> (bit%16)) & 1u;
            for (size_t i = 0; i < N; ++i) {
                const uint16_t next = r.w_[i] >> 15;
                r.w_[i] = uint16_t((r.w_[i] << 1) | carry);
                carry = next;
            }
            if (cmp_mag(r, b) >= 0) {
                mag_sub(r, b, r);
                q.w_[bit/16] |= uint16_t(1u << (bit%16));
            }
        }
        if (neg_ && !r.is_zero()) {
            mag_sub(b, r, r);
            inc_mag(q);
        }
        q.neg_ = (neg_ != b.neg_) && !is_zero_mag(q);
        r.neg_ = false; // Euclidean remainder is nonnegative
        return true;
    }

    // Bitwise operations use infinite sign extension, not modular wraparound.
    bool bit_and(const Fixed& b, Fixed& out) const { return bits(b, out, '&'); }
    bool bit_or(const Fixed& b, Fixed& out) const { return bits(b, out, '|'); }
    bool bit_xor(const Fixed& b, Fixed& out) const { return bits(b, out, '^'); }
    bool bit_not(Fixed& out) const { return bits(*this, out, '~'); }

    bool shl(size_t k, Fixed& out) const {
        if (&out == this) return false;
        if (is_zero()) { out.set_zero(); return true; }
        if (k > 16*N - length()) return false;
        out = *this;
        while (k--) out.left();
        return true;
    }
    bool shr(size_t k, Fixed& out) const {
        if (&out == this) return false;
        out = *this;
        bool lost = false;
        while (k-- && !out.is_zero()) {
            lost |= (out.w_[0] & 1u) != 0;
            out.right();
        }
        if (neg_ && lost) inc_mag(out);
        return true;
    }

    // Binary GCD: operate on two caller-owned magnitudes.
    bool gcd(const Fixed& b, Fixed& out, Fixed& tmp) const {
        if (!distinct(b, out, tmp)) return false;
        out = *this; tmp = b;
        out.neg_ = tmp.neg_ = false;
        if (out.is_zero()) { out = tmp; return true; }
        if (tmp.is_zero()) return true;
        size_t common = 0;
        while (!((out.w_[0] | tmp.w_[0]) & 1u)) {
            out.right(); tmp.right(); ++common;
        }
        while (!(out.w_[0] & 1u)) out.right();
        while (!tmp.is_zero()) {
            while (!(tmp.w_[0] & 1u)) tmp.right();
            if (cmp_mag(out,tmp) > 0) {
                mag_sub(out,tmp,out);
                while (!(out.w_[0] & 1u)) out.right();
            } else mag_sub(tmp,out,tmp);
        }
        while (common--) out.left();
        return true;
    }

    // Work arrays must not overlap inputs or outputs.
    bool lcm(const Fixed& b, Fixed& out, Fixed (&work)[3]) const {
        if (!valid_work(b,out,work)) return false;
        if (is_zero() || b.is_zero()) { out.set_zero(); return true; }
        gcd(b,work[0],work[1]);
        divrem(work[0],work[1],work[2]);
        if (!work[1].mul(b,out,work[0])) return false;
        out.neg_ = false;
        return true;
    }
    bool pow(uint16_t e, Fixed& out, Fixed (&work)[3]) const {
        if (!valid_work(*this,out,work)) return false;
        Fixed& a = work[0]; Fixed& t = work[1];
        a.set_zero(); a.w_[0] = 1;
        for (uint16_t mask = 0x8000u; mask; mask >>= 1) {
            if (mask > e) continue;
            if (!a.mul(a,t,work[2])) return false;
            if (mask & e) {
                if (!t.mul(*this,a,work[2])) return false;
            } else a = t;
        }
        out = a;
        return true;
    }
    bool rootrem(uint16_t k, Fixed& q, Fixed& r, Fixed (&work)[3]) const {
        if (!k || (neg_ && !(k&1u)) || !distinct(*this,q,r) ||
            !valid_work(*this,q,work) || !valid_work(*this,r,work)) return false;
        q.set_zero();
        const size_t n = length();
        for (size_t i = n ? (n-1)/k+1 : 0; i-- > 0;) {
            const uint16_t bit = uint16_t(1u << (i%16));
            q.w_[i/16] |= bit;
            if (!q.pow(k,r,work) || cmp_mag(r,*this)>0) q.w_[i/16] ^= bit;
        }
        q.pow(k,r,work); // accepted magnitude fits
        mag_sub(*this,r,r);
        q.neg_ = neg_;
        r.neg_ = neg_ && !r.is_zero();
        return true;
    }

private:
    bool distinct(const Fixed& b, Fixed& x, Fixed& y) const {
        return &x!=&y && &x!=this && &x!=&b && &y!=this && &y!=&b;
    }
    bool valid_work(const Fixed& b, Fixed& out, Fixed (&w)[3]) const {
        for (size_t i=0;i<3;++i) if (!distinct(b,out,w[i])) return false;
        return true;
    }
    size_t length() const {
        size_t n=16*N;
        while (n && !(w_[(n-1)/16] & (1u<<((n-1)%16)))) --n;
        return n;
    }
    void left() {
        uint16_t c=0;
        for(size_t i=0;i<N;++i){
            const uint16_t x=w_[i];
            w_[i]=uint16_t((x<<1)|c);
            c=x>>15;
        }
    }
    void right() {
        uint16_t c=0;
        for(size_t i=N;i-- > 0;){
            const uint16_t x=w_[i];
            w_[i]=uint16_t((x>>1)|c);
            c=uint16_t(x<<15);
        }
    }
    static uint16_t tc(uint16_t x,bool negative,uint32_t& carry) {
        if (!negative) return x;
        const uint32_t t=uint32_t(uint16_t(~x))+carry;
        carry=t>>16;
        return uint16_t(t);
    }
    bool bits(const Fixed& b,Fixed& out,char op) const {
        if (&out==this || &out==&b) return false;
        const bool sign=op=='&' ? neg_ && b.neg_ : op=='|' ? neg_ || b.neg_
                        : op=='^' ? neg_!=b.neg_ : !neg_;
        // A negative result with all low words zero is -2^(16N), not zero.
        for(int pass=sign?0:1;pass<2;++pass){
            uint32_t ca=1,cb=1,cr=1;
            for(size_t i=0;i<N;++i){
                const uint16_t x=tc(w_[i],neg_,ca), y=tc(b.w_[i],b.neg_,cb);
                const uint16_t z=op=='&' ? x&y : op=='|' ? x|y : op=='^' ? x^y : uint16_t(~x);
                const uint16_t m=tc(z,sign,cr);
                if(pass) out.w_[i]=m;
            }
            if(sign && cr) return false;
        }
        out.neg_=sign;
        return true;
    }
    uint16_t w_[N];
    bool neg_;

    // ---- predicates ----

    bool is_zero() const { return is_zero_mag(*this); }

    static bool is_zero_mag(const Fixed& x)
    {
        for (size_t i = 0; i < N; ++i) {
            if (x.w_[i] != 0) {
                return false;
            }
        }
        return true;
    }

    void set_zero()
    {
        for (size_t i = 0; i < N; ++i) {
            w_[i] = 0;
        }
        neg_ = false;
    }

    static int cmp_mag(const Fixed& a, const Fixed& b)
    {
        for (size_t i = N; i-- > 0;) {
            if (a.w_[i] != b.w_[i]) {
                return a.w_[i] < b.w_[i] ? -1 : 1;
            }
        }
        return 0;
    }

    // Preflight carry before touching the destination.
    static bool mag_add(const Fixed& a, const Fixed& b, Fixed& out)
    {
        uint32_t carry = 0;
        for (size_t i = 0; i < N; ++i)
            carry = (uint32_t(a.w_[i]) + b.w_[i] + carry) >> 16;
        if (carry != 0) {
            return false;
        }
        carry = 0;
        for (size_t i = 0; i < N; ++i) {
            const uint32_t cur = uint32_t(a.w_[i]) + uint32_t(b.w_[i])
                    + carry;
            out.w_[i] = uint16_t(cur);
            carry = cur >> 16;
        }
        return true; // preflight proved carry == 0 here
    }

    // |a| - |b| into out; requires |a| >= |b|. Cannot fail.
    static void mag_sub(const Fixed& a, const Fixed& b, Fixed& out)
    {
        uint32_t borrow = 0;
        for (size_t i = 0; i < N; ++i) {
            const uint32_t y = uint32_t(b.w_[i]) + borrow;
            const uint32_t x = uint32_t(a.w_[i]);
            out.w_[i] = uint16_t(x - y);
            borrow = x < y ? 1u : 0u;
        }
    }

    // x += 1 (magnitude). Cannot fail unless x is all-ones, which the
    // callers rule out.
    static void inc_mag(Fixed& x)
    {
        uint32_t carry = 1;
        for (size_t i = 0; i < N && carry != 0; ++i) {
            carry += uint32_t(x.w_[i]);
            x.w_[i] = uint16_t(carry);
            carry >>= 16;
        }
    }

    // ---- signed add/sub ----

    // Computes a (+) (-b if negate) into out. The magnitudes are
    // combined according to the effective signs; overflow is only
    // possible when the effective signs agree.
    bool add_sub(const Fixed& b, Fixed& out, bool negate) const
    {
        if (&out == this || &out == &b) {
            return false;
        }
        const bool bn = b.neg_ != negate; // effective sign of b operand
        if (neg_ == bn) {
            // Same effective sign: magnitudes add.
            if (!mag_add(*this, b, out)) {
                return false;
            }
            out.neg_ = neg_ && !is_zero_mag(out);
            return true;
        }
        // Different effective signs: magnitudes subtract; the result
        // magnitude is at most the larger operand, so it fits.
        const int c = cmp_mag(*this, b);
        if (c > 0) {
            mag_sub(*this, b, out);
            out.neg_ = neg_ && !is_zero_mag(out);
        } else if (c < 0) {
            mag_sub(b, *this, out);
            out.neg_ = bn && !is_zero_mag(out);
        } else {
            out.set_zero(); // equal magnitudes: canonical zero
        }
        return true;
    }

};

} // namespace razryad

#endif
