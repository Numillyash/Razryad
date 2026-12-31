    if (b.size() == 1) {
        divmod_short(a,b,q,r);
        return;
    }
    if (cmp(a, b) < 0) {
        q.clear();
        r = a;
        return;
    }
    const std::size_t n = b.size();

    {
        // Fast path: power-of-two divisor. b == 2^pos with
        // pos = (n-1)*64 + bs, bs = trailing zeros of the top word
        // (mirrors division.rs power_two_split: ws = n-1, bs = tz).
        const std::uint64_t top = b[n - 1];
        bool pow2 = top != 0 && (top & (top - 1)) == 0;
        for (std::size_t i = 0; pow2 && i + 1 < n; ++i) {
            pow2 = (b[i] == 0);
        }
        if (pow2) {
            const std::size_t ws = n - 1;
            unsigned bs = 0;
            for (std::uint64_t t = top; (t & 1) == 0; t >>= 1) {
                ++bs; // terminates: top != 0; bs ends in 0..=63
            }
            const std::size_t m = a.size(); // m >= n > ws since a >= b
            q.clear();
            q.reserve(m - ws);
            for (std::size_t i = ws; i < m; ++i) {
                const std::uint64_t lo = a[i] >> bs; // >> 0 is identity
                const std::uint64_t hi =
                        (bs != 0 && i + 1 < m)
                                ? (a[i + 1] << (64 - bs)) // 1..=63
                                : std::uint64_t(0);
                q.push_back(lo | hi);
            }
            trim(q);
            r.clear();
            r.reserve(ws + (bs != 0 ? 1 : 0));
            for (std::size_t i = 0; i < ws; ++i) {
                r.push_back(a[i]);
            }
            if (bs != 0) { // ws < m is guaranteed by a >= b
                r.push_back(a[ws] & ((std::uint64_t(1) << bs) - 1));
            }
            trim(r);
            return;
        }

        // Fast path: same bit length, a >= b (checked above). Both
        // live in [2^k, 2^(k+1)) with the same k, so a < 2b: the
        // quotient is exactly 1. (Equal sizes plus cmp >= 0 force
        // a[n-1] >= b[n-1] != 0, so leading_zeros sees nonzero tops.)
        if (a.size() == n
                && detail::leading_zeros(a[n - 1])
                        == detail::leading_zeros(b[n -1])) {
            q.assign(1, std::uint64_t(1));
            r = sub(a, b); // words::sub, trims the result
            return;
        }
    }

    if (n < 8) {
        divmod_short(a, b, q, r);
        return;
    }

    // General path: div.hpp Knuth D with 64-bit carries, unchanged.
    const std::size_t digits = a.size() - n + 1;
    q.assign(digits, std::uint64_t(0));
    const unsigned s = detail::leading_zeros(b[n - 1]);
    std::vector<std::uint64_t> u;
    std::vector<std::uint64_t> vb;
    const std::vector<std::uint64_t>* vp;
    if (s == 0) {
        // Skip the normalization: borrow the divisor without copying
        // or allocating, and give the dividend one working copy with
        // the Knuth carry word appended. The unnormalize pass below
        // is the identity here and is skipped entirely.
        u.reserve(a.size() + 1);
        u.assign(a.begin(), a.end());
        u.push_back(0);
        vp = &b;
    } else {
        u = detail::shifted(a, s);
        vb = detail::shifted(b, s);
        vp = &vb;
    }
    const std::vector<std::uint64_t>& v = *vp;
