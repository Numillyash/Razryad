// toom.hpp - RZ-Q142: one-level Toom-3 (Cook-Toom) full unsigned product
// for W64 BigUint operands. C++17, standard library only.
//
// Split each operand into three k-word pieces with k = ceil(max length / 3),
// so a(x) = a2*x^2 + a1*x + a0 and b(x) = b2*x^2 + b1*x + b0 over the base
// B = 2^(64k). Evaluate the product polynomial at the five points
// 0, 1, -1, 2 and infinity with signed BigInt arithmetic, interpolate the
// coefficients by exact division (divrem by 2 and 3, zero remainder
// verified), and recombine the nonnegative coefficients directly by
// shifted words. Leaf products go through the existing BigUint::mul.
#pragma once

#include "razryad.hpp"

#include <cstdint>
#include <stdexcept>
#include <utility>
#include <vector>

namespace razryad {
namespace detail {

// Exact division of a signed value by a small positive divisor: the
// remainder must be zero (verified), the quotient is returned.
inline BigInt exact_div(BigInt v, std::uint64_t d)
{
    const BigInt dval = BigInt::from_biguint(
            BigUint::from_words(std::vector<std::uint64_t>{d}));
    const auto [q, r] = v.divrem(dval);
    if (!r.is_zero()) {
        throw std::domain_error("toom3: inexact division");
    }
    return q;
}

} // namespace detail

inline BigUint toom3(const BigUint& a, const BigUint& b)
{
    if (a.is_zero() || b.is_zero()) {
        return BigUint();
    }
    const std::vector<std::uint64_t>& wa = a.words();
    const std::vector<std::uint64_t>& wb = b.words();
    const size_t la = wa.size();
    const size_t lb = wb.size();
    const size_t maxlen = la > lb ? la : lb;
    const size_t k = (maxlen + 2) / 3;

    // Three k-word pieces per operand, zero-extended on the high side.
    auto piece = [k](const std::vector<std::uint64_t>& w, size_t i) {
        const size_t lo = i * k;
        if (lo >= w.size()) {
            return BigUint();
        }
        const size_t hi = (i + 1) * k < w.size() ? (i + 1) * k : w.size();
        return BigUint::from_words(
                std::vector<std::uint64_t>(w.begin() + lo, w.begin() + hi));
    };
    const BigInt A0 = BigInt::from_biguint(piece(wa, 0));
    const BigInt A1 = BigInt::from_biguint(piece(wa, 1));
    const BigInt A2 = BigInt::from_biguint(piece(wa, 2));
    const BigInt B0 = BigInt::from_biguint(piece(wb, 0));
    const BigInt B1 = BigInt::from_biguint(piece(wb, 1));
    const BigInt B2 = BigInt::from_biguint(piece(wb, 2));

    // Values at the evaluation points 0, 1, -1, 2; infinity is the
    // leading-piece product a2*b2.
    const BigInt V0 = A0.mul(B0);
    const BigInt V1 = A2.add(A1).add(A0).mul(B2.add(B1).add(B0));
    const BigInt Vm1 = A2.sub(A1).add(A0).mul(B2.sub(B1).add(B0));
    const BigInt V2 = A2.shl(2).add(A1.shl(1)).add(A0)
                            .mul(B2.shl(2).add(B1.shl(1)).add(B0));
    const BigInt Vi = A2.mul(B2);

    // Even/odd parts yield c2 and c1+c3. At x=2 the odd part
    // divided by 2 is c1+4*c3; the remaining difference is 3*c3.
    const auto& c0 = V0;
    const auto& c4 = Vi;
    const BigInt odd = detail::exact_div(V1.sub(Vm1), 2);
    const BigInt c2 = detail::exact_div(V1.add(Vm1), 2).sub(c0).sub(c4);
    const BigInt twice = detail::exact_div(V2.sub(c0).sub(c4.shl(4)), 2);
    const BigInt c3 = detail::exact_div(twice.sub(c2.shl(1)).sub(odd), 3);
    const BigInt c1 = odd.sub(c3);

    // Recombine: result = c0 + c1*B + c2*B^2 + c3*B^3 + c4*B^4 with
    // B = 2^(64k); each coefficient is nonnegative, so its words are
    // added directly at the shifted word offset i*k with carry.
    const size_t total = la + lb;
    std::vector<std::uint64_t> acc(total, 0);
    auto add_shifted = [&acc, k](const BigInt& c, size_t i) {
        if (c.compare(BigInt()) < 0) {
            throw std::domain_error("toom3: negative coefficient");
        }
        const std::vector<std::uint64_t>& w = c.magnitude().words();
        const size_t off = i * k;
        if (!w.empty() && (off > acc.size() || w.size() > acc.size()-off))
            throw std::logic_error("toom3: coefficient out of bounds");
        std::uint64_t carry = 0;
        for (size_t j = 0; j < w.size(); ++j) {
            const auto t = __uint128_t(acc[off + j]) + w[j] + carry;
            acc[off + j] = std::uint64_t(t);
            carry = std::uint64_t(t >> 64);
        }
        for (size_t j = off + w.size(); carry && j < acc.size(); ++j) {
            const auto t = __uint128_t(acc[j]) + carry;
            acc[j] = std::uint64_t(t);
            carry = std::uint64_t(t >> 64);
        }
        if (carry) throw std::logic_error("toom3: carry out of bounds");
    };
    add_shifted(c0, 0);
    add_shifted(c1, 1);
    add_shifted(c2, 2);
    add_shifted(c3, 3);
    add_shifted(c4, 4);
    return BigUint::from_words(std::move(acc));
}

} // namespace razryad