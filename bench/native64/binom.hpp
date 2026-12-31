        if (n <= 10000 && k >= 64 && 40*k >= n && (k >= 96 || n <= 1024)) {
            std::vector<char> composite(n + 1, 0);
            for (std::uint32_t p = 2; p * p <= n; ++p) {
                if (!composite[p]) {
                    for (std::uint32_t m = p * p; m <= n; m += p) {
                        composite[m] = 1;
                    }
                }
            }
            std::vector<std::uint64_t> factors;
            std::uint64_t v = 1;
            for (std::uint32_t p = 2; p <= n; ++p) {
                if (composite[p]) continue;
                // Legendre: v_p(n!) - v_p(k!) - v_p((n-k)!); each floor
                // difference is 0 or 1, so the running sum never underflows.
                std::uint32_t e = 0;
                for (std::uint64_t q = p; q <= n; q *= p) {
                    e += std::uint32_t(n / q) - std::uint32_t(k / q)
                           - std::uint32_t((n - k) / q);
                }
                if (!e) continue;
                // Pack consecutive factors across primes until the next product overflows.
                for (std::uint32_t left = e; left; --left) {
                    if (__uint128_t(v) * p > ~std::uint64_t(0)) {
                        factors.push_back(v);
                        v = 1;
                    }
                    v *= p;
                }
            }
            factors.push_back(v);
            // Balanced product: pair adjacent factors level by level.
            std::vector<BigUint> level;
            level.reserve(factors.size());
            for (const std::uint64_t f : factors) {
                level.push_back(BigUint::from_words({f}));
            }
            while (level.size() > 1) {
                std::vector<BigUint> next;
                next.reserve((level.size() + 1) / 2);
                for (size_t i = 0; i < level.size(); i += 2) {
                    if (i + 1 == level.size()) {
                        next.push_back(std::move(level[i]));
                    } else {
                        next.push_back(level[i].mul(level[i + 1]));
                    }
                }
                level = std::move(next);
            }
            return BigInt::from_biguint(std::move(level[0]));
        }
