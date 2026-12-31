        // Experimental 2n/n only. B = 2^(64*h), n = 2h, b >= B^2/2.
        const auto n = b.words_.size();
        if (n > 128 && n % 2 == 0 && b.words_.back() >> 63
                && a.words_.size() > n && a.words_.size() - n > n/2 && a.words_.size() - n <= n
                // The baseline skips the zero digits of a shifted divisor.
                && !(a.words_.size() - n == n && a.words_.back() == b.words_.back()
                     && std::equal(b.words_.begin(), b.words_.end(), a.words_.begin()+n))) {
            const auto h = n / 2;
            auto split = [](const BigUint& x, size_t k) {
                const auto& w = x.words_;
                auto mid = w.begin() + std::min(k, w.size());
                return std::make_pair(from_words({mid, w.end()}), from_words({w.begin(), mid}));
            };
            auto join = [h](const BigUint& hi, const BigUint& lo) {
                auto v = lo.words_;
                v.resize(h, 0);
                v.insert(v.end(), hi.words_.begin(), hi.words_.end());
                return from_words(std::move(v));
            };
            const auto halves = split(b, h);
            const auto& bh = halves.first;
            const auto& bl = halves.second;
            const auto one = from_words({1});
            // Divide u*B + l by b, given u < b and l < B.
            auto step = [&](const BigUint& u, const BigUint& l) {
                auto [q, r] = divrem(u, bh);
                if (q.words_.size() > h) {
                    q = from_words(std::vector<std::uint64_t>(h, UINT64_MAX));
                    r = u.sub(q.mul(bh));
                }
                auto tail = join(r, l);
                const auto product = q.mul(bl);
                while (tail.compare(product) < 0) {
                    q = q.sub(one);
                    tail = tail.add(b);
                }
                return std::make_pair(std::move(q), tail.sub(product));
            };
            auto [u, low] = split(a, n);
            auto [mid, last] = split(low, h);
            const bool carry = u.compare(b) >= 0;
            if (carry) u = u.sub(b);
            auto [qh, r] = step(u, mid);
            auto [ql, rem] = step(r, last);
            if (carry) {
                qh.words_.resize(h + 1, 0);
                qh.words_[h] = 1;
            }
            return {join(qh, ql), std::move(rem)};
        }
