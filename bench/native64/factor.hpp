    static BigUint factorial(unsigned n)
    {
        if (n > 10000) throw std::domain_error("factorial limit");
        if (n <= 20) {
            std::uint64_t v = 1;
            for (unsigned i = 2; i <= n; ++i) v *= i;
            return from_words({v});
        }
        // Strip powers of two, packing odd factors into machine words.
        std::vector<std::uint64_t> leaves;
        leaves.reserve(n / 5 + 1);
        std::uint64_t v = 1;
        unsigned shift = 0;
        for (unsigned i = 2; i <= n; ++i) {
            const unsigned zeros = __builtin_ctz(i);
            shift += zeros;
            const unsigned odd = i >> zeros;
            const __uint128_t next = __uint128_t(v) * odd;
            if (next >> 64) {
                leaves.push_back(v);
                v = odd;
            } else {
                v = static_cast<std::uint64_t>(next);
            }
        }
        leaves.push_back(v);
        const auto acc = product(leaves.data(), leaves.size());
        auto words = words::detail::shifted(acc.words(), shift % 64);
        words.insert(words.begin(), shift / 64, 0);
        return from_words(std::move(words));
    }

private:
    static BigUint product(const std::uint64_t* p, std::size_t n)
    {
        if (n == 1) return from_words({*p});
        const auto mid = n / 2;
        return product(p, mid).mul(product(p + mid, n - mid));
    }
