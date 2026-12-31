    BigInt shl(std::uint32_t k) const
    {
        const std::vector<std::uint64_t>& w = mag_.words();
        if (k == 0) {
            return *this;
        }
        if (w.empty()) {
            BigInt out; // zero stays canonical (+0)
            out.sign_ = 1;
            return out;
        }
        const size_t n = w.size();
        const size_t ws = k / 64;
        const unsigned bs = k % 64;
        std::vector<std::uint64_t> out(n + ws + (bs != 0));
        if (bs == 0) {
            std::copy(w.begin(), w.end(), out.begin() + ws);
        } else {
            std::uint64_t carry = 0;
            for (size_t i = 0; i < n; ++i) {
                const std::uint64_t cur = w[i];
                out[ws + i] = (cur << bs) | carry;
                carry = cur >> (64 - bs);
            }
            out[n + ws] = carry;
            if (carry == 0) {
                out.pop_back();
            }
        }
        BigInt res;
        res.mag_ = BigUint::from_words(std::move(out));
        res.sign_ = sign_;
        return res;
    }

    // Floor division: if a negative input lost any bit, increment the magnitude.
    BigInt shr(std::uint32_t k) const
    {
        const std::vector<std::uint64_t>& w = mag_.words();
        const size_t n = w.size();
        if (k == 0) return *this;
        if (k / 64 >= n) {
            BigInt out;
            if (sign_ < 0 && n != 0) {
                out.mag_ = BigUint::from_words({1});
                out.sign_ = -1;
            }
            return out;
        }
        const size_t ws = k / 64;
        const unsigned bs = k % 64;
        const size_t m = n - ws;
        if (bs == 0 && sign_ >= 0) {
            return from_biguint(BigUint::from_words({w.begin() + ws, w.end()}));
        }
        const bool round = sign_ < 0 && buf_ctz(w) < k;
        std::vector<std::uint64_t> out(m + (round ? 1 : 0));
        if (bs == 0) {
            std::copy(w.begin() + ws, w.end(), out.begin());
        } else {
            for (size_t i = 0; i + 1 < m; ++i) {
                out[i] = (w[ws + i] >> bs) | (w[ws + i + 1] << (64 - bs));
            }
            out[m - 1] = w.back() >> bs;
        }
        if (round) {
            std::uint64_t carry = 1;
            for (size_t i = 0; i < out.size() && carry != 0; ++i) {
                carry = (out[i] == 0xFFFFFFFFFFFFFFFFULL);
                out[i] += 1;
            }
        }
        BigInt res;
        res.mag_ = BigUint::from_words(std::move(out));
        res.sign_ = sign_;
        return res;
    }
