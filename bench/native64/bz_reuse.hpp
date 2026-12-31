            // The upper dividend becomes the running remainder, then the output.
            const auto h = n / 2;
            auto bh = from_words({b.words_.begin()+h, b.words_.end()});
            auto bl = from_words({b.words_.begin(), b.words_.begin()+h});
            BigUint u;
            auto& v = u.words_;
            v.reserve(n + 1);
            v.assign(a.words_.begin()+n, a.words_.end());
            auto subtract = [&](const BigUint& rhs) {
                // Both calls have u >= rhs. No borrow can escape.
                std::uint64_t borrow = 0;
                size_t i = 0;
                for (; i < rhs.words_.size(); ++i) {
                    const auto diff = __uint128_t(v[i]) - rhs.words_[i] - borrow;
                    v[i] = std::uint64_t(diff);
                    borrow = std::uint64_t(diff >> 127);
                }
                while (borrow) borrow = v[i++]-- == 0;
                words::trim(v);
            };
            const bool carry = u.compare(b) >= 0;
            if (carry) subtract(b);
            auto step = [&](size_t offset) {
                auto [digit, rest] = divrem(u, bh);
                if (digit.words_.size() > h) {
                    digit = from_words(std::vector<std::uint64_t>(h, UINT64_MAX));
                    rest = u.sub(digit.mul(bh));
                }
                // u is dead after estimation. Borrow the low block directly.
                const auto first = a.words_.begin() + offset;
                v.assign(first, first + h);
                v.insert(v.end(), rest.words_.begin(), rest.words_.end());
                words::trim(v);
                const auto product = digit.mul(bl);
                while (u.compare(product) < 0) {
                    digit = digit.sub(from_words({1}));
                    u = u.add(b);
                }
                subtract(product);
                return digit;
            };
            auto high = step(h);
            auto low = step(0);
            std::vector<std::uint64_t> out;
            out.reserve(n + carry);
            out.assign(low.words_.begin(), low.words_.end());
            out.resize(h, 0);
            out.insert(out.end(), high.words_.begin(), high.words_.end());
            if (carry) {
                out.resize(n, 0);
                out.push_back(1);
            }
            return {from_words(std::move(out)), std::move(u)};
        }
