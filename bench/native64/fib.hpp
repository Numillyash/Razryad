    static BigInt fibonacci(std::uint32_t n)
    {
        // Native u64 prefix: least t with n >> t <= 92 (F(93) <
        // 2^64 <= F(94)); every native intermediate is <= F(93),
        // so nothing wraps in release or debug.
        std::uint32_t t = 0;
        while ((n >> t) > 92) {
            ++t;
        }
        const std::uint32_t p = n >> t;
        std::uint64_t fa = 0, fb = 1; // (F(0), F(1))
        for (std::uint32_t mask = std::uint32_t(1) << 31; mask;
                mask >>= 1) {
            if (mask > p) continue;
            const std::uint64_t c = fa * (fb + fb - fa); // F(2k)
            const std::uint64_t d = fa * fa + fb * fb;   // F(2k+1)
            if (p & mask) {
                fa = d;
                fb = c + d;
            } else {
                fa = c;
                fb = d;
            }
        }
        // Exact fast doubling for the remaining t bits.
        BigUint a = BigUint::from_words({fa});
        if (!t) return from_biguint(std::move(a));
        BigUint b = BigUint::from_words({fb});
        for (std::uint32_t mask = t ? (std::uint32_t(1) << (t - 1)) : 0;
                mask; mask >>= 1) {
            if (mask==1) {
                if (n&1) return from_biguint(a.square().add(b.square()));
                return from_biguint(a.mul(b.add(b).sub(a)));
            }
            BigUint c = a.mul(b.add(b).sub(a));
            BigUint d = a.square().add(b.square());
            if (n & mask) {
                b = c.add(d);
                a = std::move(d);
            } else {
                a = std::move(c);
                b = std::move(d);
            }
        }
        return from_biguint(std::move(a));
    }
