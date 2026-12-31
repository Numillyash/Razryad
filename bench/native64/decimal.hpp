    static std::optional<BigUint> parse(const std::string& s)
    {
        if (s.empty()) {
            return std::nullopt;
        }
        for (char c : s) {
            if (c < '0' || c > '9') {
                return std::nullopt;
            }
        }
        // Radix 10^19: the largest chunk fits one u64 word.
        constexpr std::uint64_t base = 10'000'000'000'000'000'000ULL;
        BigUint out;
        std::vector<std::uint64_t>& w = out.words_;
        const std::size_t n = s.size();
        w.reserve(n/19+1);
        for (std::size_t i = 0, take = (n % 19 == 0) ? 19 : n % 19;
                i < n; i += take, take = 19) {
            std::uint64_t chunk = 0;
            for (std::size_t k = 0; k < take; ++k) {
                chunk = chunk * 10 + std::uint64_t(s[i + k] - '0');
            }
            // out = out * base + chunk in place; the carry stays below
            // base (< 2^64), so at most one word is appended per chunk.
            std::uint64_t carry = chunk;
            for (std::size_t j = 0; j < w.size(); ++j) {
                const __uint128_t cur = __uint128_t(w[j]) * base + carry;
                w[j] = std::uint64_t(cur);
                carry = std::uint64_t(cur >> 64);
            }
            if (carry) {
                w.push_back(carry);
            }
        }
        words::trim(w);
        return out;
    }

    std::string to_string() const
    {
        if (words_.empty()) {
            return "0";
        }
        // Radix 10^19: in-place single-word long division on a clone.
        constexpr std::uint64_t base = 10'000'000'000'000'000'000ULL;
        std::vector<std::uint64_t> w = words_;
        std::vector<std::uint64_t> chunks; // least significant first
        std::size_t len = w.size();
        while (len > 0) {
            // rem < base is the loop invariant that makes the raw
            // divide_word (divq) quotient representable:
            // (rem << 64) | word < base * 2^64, so each quotient
            // digit fits one word.
            std::uint64_t rem = 0;
            for (std::size_t i = len; i-- > 0;) {
                w[i] = x64::divide_word(rem, w[i], base, rem);
            }
            chunks.push_back(rem);
            while (len > 0 && w[len - 1] == 0) {
                --len;
            }
        }
        // Append from the most significant chunk down; no front
        // prepends.
        std::string out;
        std::uint64_t top = chunks.back();
        char buf[20];
        int bl = 0;
        while (top > 0) {
            buf[bl++] = static_cast<char>('0' + top % 10);
            top /= 10;
        }
        out.reserve((chunks.size() - 1) * 19
                    + static_cast<std::size_t>(bl));
        for (int j = bl - 1; j >= 0; --j) {
            out.push_back(buf[j]);
        }
        for (std::size_t ci = chunks.size() - 1; ci-- > 0;) {
            std::uint64_t v = chunks[ci];
            bl = 0;
            while (v > 0) {
                buf[bl++] = static_cast<char>('0' + v % 10);
                v /= 10;
            }
            for (int pad = 19 - bl; pad > 0; --pad) {
                out.push_back('0');
            }
            for (int j = bl - 1; j >= 0; --j) {
                out.push_back(buf[j]);
            }
        }
        return out;
    }
