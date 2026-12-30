inline void divmod_words(const std::vector<std::uint64_t>& a,
        const std::vector<std::uint64_t>& b,
        std::vector<std::uint64_t>& q,
        std::vector<std::uint64_t>& r)
{
    if (cmp(a, b) < 0) {
        q.clear();
        r = a;
        return;
    }
    const std::size_t n = b.size();
    const std::size_t digits = a.size() - n + 1;
    q.assign(digits, std::uint64_t(0));
    const unsigned s = detail::leading_zeros(b[n - 1]);
    std::vector<std::uint64_t> u = detail::shifted(a, s);
    const std::vector<std::uint64_t> v = detail::shifted(b, s);
    const std::uint64_t top = v[n - 1];
    const std::uint64_t v2 = v[n - 2];

    for (std::size_t j = digits; j-- > 0;) {
        // Knuth D3. Reuse the hardware remainder; when the high word
        // equals top, clamp the digit and form rem = low + top instead.
        std::uint64_t digit, rem;
        const auto high=u[j+n], low=u[j+n-1];
        bool wide=false;
        if (high < top) {
            digit=x64::divide_word(high, low, top, rem);
        } else {
            digit=UINT64_MAX;
            rem=low+top;
            wide=rem<low;
        }
        while (!wide && __uint128_t(digit)*v2 >
               ((__uint128_t(rem)<<64) | u[j+n-2])) {
            --digit;
            rem+=top;
            wide=rem<top;
        }
        // Multiply-subtract u[j..j+n] -= digit*v[0..n-1] with a 64-bit
        // borrow. product = digit*v[i] + borrow < 2^128 keeps every
        // intermediate (sum, hi, borrow) inside 64 bits.
        std::uint64_t borrow = 0;
#if defined(__x86_64__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE) && !defined(RZ_NO_SUBMUL)
        if (n>=8 && x64::available()) {
            borrow=x64::submul(digit,v.data(),u.data()+j,n);
        } else
#endif
        for (std::size_t i = 0; i < n; ++i) {
            const __uint128_t prod = __uint128_t(digit) * v[i];
            const std::uint64_t plo2 = static_cast<std::uint64_t>(prod);
            const std::uint64_t phi2 =
                    static_cast<std::uint64_t>(prod >> 64);
            const std::uint64_t x = u[j + i];
            const std::uint64_t sum = plo2 + borrow;
            const std::uint64_t c = std::uint64_t(sum < plo2);
            const std::uint64_t hi = phi2 + c;
            const std::uint64_t d = x - sum;
            const std::uint64_t under = std::uint64_t(x < sum);
            u[j + i] = d;
            borrow = hi + under;
        }
        const std::uint64_t xtop = u[j + n];
        const std::uint64_t dtop = xtop - borrow;
        const bool under_top = std::uint64_t(xtop < borrow);
        u[j + n] = dtop;
        if (under_top) {
            // The estimate can still be one too large: restore one
            // divisor with a 64-bit carry add. The carry out of the
            // top word cancels the borrow.
            --digit;
            std::uint64_t carry = 0;
            for (std::size_t i = 0; i < n; ++i) {
                const std::uint64_t x2 = u[j + i];
                const std::uint64_t sum2 = x2 + v[i];
                const std::uint64_t c2a = std::uint64_t(sum2 < x2);
                const std::uint64_t sum3 = sum2 + carry;
                const std::uint64_t c2b = std::uint64_t(sum3 < sum2);
                u[j + i] = sum3;
                carry = c2a + c2b;
            }
            const std::uint64_t x3 = u[j + n];
            const std::uint64_t sum4 = x3 + carry;
            u[j + n] = sum4;
            // The restored value is nonnegative and below 2^(64n), so
            // the top word lands on zero; a wrap of sum4 is the expected
            // two's-complement carry-out and is discarded, exactly as
            // the u128 baseline does.
        }
        q[j] = digit;
    }
    // Unnormalize the remainder; the shift is the identity when s == 0.
    if (s != 0) {
        for (std::size_t i = 0; i < n; ++i) {
            u[i] = (u[i + 1] << (64 - s)) | (u[i] >> s);
        }
    }
    u.resize(n);
    trim(q);
    trim(u);
    r = std::move(u);
}
