        // N = high*B^2 + mid*B + low. Keep high >= B^2 so a
        // single decrement suffices even if the trial digit equals B.
        if (words_.size() >= 32) {
            const size_t k = (words_.size() - 1) / 4;
            const auto begin = words_.begin();
            const auto high = from_words({begin + 2*k, words_.end()});
            auto [s, r] = high.sqrtrem();
            auto join = [k](const BigUint& upper, auto first) {
                std::vector<std::uint64_t> v;
                v.reserve(k + upper.words_.size());
                v.insert(v.end(), first, first + k);
                v.insert(v.end(), upper.words_.begin(), upper.words_.end());
                return from_words(std::move(v));
            };
            auto [q, u] = divrem(join(r, begin + k), s.add(s));
            std::vector<std::uint64_t> digits(k, 0);
            digits.insert(digits.end(), s.words_.begin(), s.words_.end());
            BigUint x = from_words(std::move(digits)).add(q);
            BigUint tail = join(u, begin);
            const auto sq = q.square();
            if (tail.compare(sq) < 0) {
                // N - (x-1)^2 = tail - q^2 + 2*x - 1.
                const auto prev = x.sub(from_words({1}));
                return {prev, tail.add(x).add(prev).sub(sq)};
            }
            return {std::move(x), tail.sub(sq)};
        }
