inline BigInt BigInt::bitwise(const BigInt& other, int mode) const
{
    const std::vector<std::uint64_t>& wa = mag_.words();
    const std::vector<std::uint64_t>& wb = other.mag_.words();
    // Both nonnegative: word operations on the zero-extended
    // magnitudes. The general path's width = max(bitlen) + 1 forces a
    // zero top bit here, so the sign buffers, the negation check and
    // the sign word drop out; from_words trims trailing zeros.
    if (sign_ >= 0 && other.sign_ >= 0) {
        const size_t n = wa.size() < wb.size() ? wa.size() : wb.size();
        if (mode == 0) {
            std::vector<std::uint64_t> r(n);
            for (size_t i = 0; i < n; ++i) {
                r[i] = wa[i] & wb[i];
            }
            return from_biguint(BigUint::from_words(std::move(r)));
        }
        std::vector<std::uint64_t> r = wa.size() >= wb.size() ? wa : wb;
        if (mode == 1) {
            for (size_t i = 0; i < n; ++i) {
                r[i] = wa[i] | wb[i];
            }
        } else {
            for (size_t i = 0; i < n; ++i) {
                r[i] = wa[i] ^ wb[i];
            }
        }
        return from_biguint(BigUint::from_words(std::move(r)));
    }
    const size_t la = bit_length(mag_);
    const size_t lb = bit_length(other.mag_);
    const size_t width = (la > lb ? la : lb) + 1;
    const size_t nw = (width + 63) / 64;
    // Fold both sign-extended operands into one result. For -A = ~(A-1)
    // the borrow stops at the first nonzero limb; higher limbs invert.
    std::vector<std::uint64_t> r(nw, mode == 0 ? ~std::uint64_t(0) : 0);
    auto fold = [&](const auto& m, bool negative, auto op) {
        size_t i = 0;
        if (negative) {
            while (i < m.size() && m[i] == 0) {
                r[i] = op(r[i], 0);
                ++i;
            }
            if (i == m.size()) negative = false;
        }
        if (negative) {
            r[i] = op(r[i], ~(m[i] - 1));
            for (++i; i < m.size(); ++i) r[i] = op(r[i], ~m[i]);
        } else {
            for (; i < m.size(); ++i) r[i] = op(r[i], m[i]);
        }
        const std::uint64_t pad = negative ? ~std::uint64_t(0) : 0;
        for (; i < nw; ++i) r[i] = op(r[i], pad);
    };
    auto both = [&](auto op) {
        fold(wa, sign_ < 0, op);
        fold(wb, other.sign_ < 0, op);
    };
    if (mode == 0) both([](auto x, auto y) { return x & y; });
    else if (mode == 1) both([](auto x, auto y) { return x | y; });
    else both([](auto x, auto y) { return x ^ y; });
    // The top bit decides the sign; a negative result converts back
    // through two's-complement negation (~r + 1).
    if ((r[nw - 1] & 0x8000000000000000ULL) == 0) {
        return from_biguint(BigUint::from_words(std::move(r)));
    }
    __uint128_t carry = 1;
    for (size_t i = 0; i < nw; ++i) {
        const __uint128_t t = __uint128_t(~r[i]) + carry;
        r[i] = static_cast<std::uint64_t>(t);
        carry = t >> 64;
    }
    // carry is zero: the magnitude of a negative nw-bit value fits.
    BigInt out;
    out.mag_ = BigUint::from_words(std::move(r));
    out.sign_ = out.mag_.is_zero() ? 1 : -1;
    return out;
}
