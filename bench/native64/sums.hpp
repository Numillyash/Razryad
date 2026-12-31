inline std::vector<std::uint64_t> add(
        const std::vector<std::uint64_t>& a,
        const std::vector<std::uint64_t>& b)
{
    const size_t na = a.size(), nb = b.size();
    const size_t lo = na < nb ? na : nb;   // common words
    const size_t hi = na < nb ? nb : na;   // longer operand
    std::vector<std::uint64_t> out;
    out.reserve(hi + 1);
    __uint128_t carry = 0;
    size_t i = 0;
    for (; i < lo; ++i) {
        carry += __uint128_t(a[i]) + __uint128_t(b[i]);
        out.push_back(static_cast<std::uint64_t>(carry));
        carry >>= 64;
    }
    const std::vector<std::uint64_t>& tail = na >= nb ? a : b;
    for (; i < hi; ++i) {
        carry += __uint128_t(tail[i]);
        out.push_back(static_cast<std::uint64_t>(carry));
        carry >>= 64;
    }
    if (carry != 0) {
        out.push_back(static_cast<std::uint64_t>(carry));
    }
    return out;
}

// Requires a >= b.
inline std::vector<std::uint64_t> sub(
        const std::vector<std::uint64_t>& a,
        const std::vector<std::uint64_t>& b)
{
    std::vector<std::uint64_t> out;
    out.reserve(a.size());
    __uint128_t borrow = 0;
    const size_t nb = std::min(a.size(), b.size());
    size_t i = 0;
    for (; i < nb; ++i) {
        const __uint128_t y = __uint128_t(b[i]) + borrow;
        out.push_back(static_cast<std::uint64_t>(
                __uint128_t(a[i]) - y));
        borrow = __uint128_t(a[i]) < y ? __uint128_t(1)
                                         : __uint128_t(0);
    }
    // Tail: only the minuend and any pending borrow (plain 64-bit).
    std::uint64_t bo = static_cast<std::uint64_t>(borrow);
    for (; i < a.size(); ++i) {
        const std::uint64_t d = a[i] - bo;
        bo = a[i] < bo ? 1 : 0;
        out.push_back(d);
    }
    trim(out);
    return out;
}
