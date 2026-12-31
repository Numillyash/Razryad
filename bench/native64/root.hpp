        // For nonzero m < 2^degree the magnitude of the root is 1.
        if (degree >= bits) {
            BigInt unit = from_biguint(BigUint::from_words({1}));
            unit.sign_ = sign_;
            return {unit,sub(unit)};
        }
        // For a tiny root of high degree a few bit trials are cheaper.
        if (degree <= 32 && (bits <= 64 || degree <= 16 || bits > 10*degree)) {
            BigInt x;
            if (bits >= 4096) {
                // Solve the upper half first. Dropping degree*t words
                // scales the real root by exactly 2^(64*t).
                const size_t t = w.size()/(2*degree);
                auto high = from_biguint(BigUint::from_words({w.begin()+degree*t,w.end()}));
                auto upper = high.rootrem(degree).first.mag_.add(BigUint::from_words({1}));
                std::vector<std::uint64_t> v(t,0);
                v.insert(v.end(),upper.words().begin(),upper.words().end());
                x = from_biguint(BigUint::from_words(std::move(v)));
            } else {
                // m = prefix * 2^(shift*k) + tail. Find the first integer
                // whose kth power exceeds prefix. This gives a strict upper bound.
                const size_t shift = bits<=64 ? 0 : (bits-65)/degree+1;
                const size_t skip = shift*degree;
                const auto idx = skip/64;
                const unsigned off = skip%64;
                std::uint64_t prefix = w[idx] >> off;
                if (off && idx+1<w.size()) prefix |= w[idx+1] << (64-off);
                std::uint64_t lo = 1, hi = std::uint64_t(1) << ((bits-skip-1)/degree+1);
                while (hi-lo>1) {
                    const auto mid = (lo+hi)/2;
                    __uint128_t v = 1;
                    for (std::uint32_t j=0; j<degree && v<=prefix; ++j) v *= mid;
                    if (v<=prefix) lo=mid; else hi=mid;
                }
                if (!shift) {
                    x = from_biguint(BigUint::from_words({lo}));
                    x.sign_ = sign_;
                    return {x,sub(x.pow(degree))};
                }
                std::vector<std::uint64_t> digits(shift/64,0);
                const auto seed = __uint128_t(hi) << (shift%64);
                digits.push_back(std::uint64_t(seed));
                if (seed>>64) digits.push_back(std::uint64_t(seed>>64));
                x = from_biguint(BigUint::from_words(std::move(digits)));
            }
            const auto k = BigUint::from_words({degree});
            const auto factor = BigUint::from_words({degree-1});
            for (;;) {
                const auto p = degree==3 ? x.square() : x.pow(degree-1);
                const auto q = BigUint::divrem(mag_,p.mag_).first;
                auto y = BigUint::divrem(factor.mul(x.mag_).add(q),k).first;
                if (y.compare(x.mag_)>=0) {
                    auto rem = mag_.sub(x.mag_.mul(p.mag_));
                    x.sign_ = sign_;
                    auto r = from_biguint(std::move(rem));
                    if (!r.is_zero()) r.sign_ = sign_;
                    return {std::move(x),std::move(r)};
                }
                x.mag_ = std::move(y);
            }
        }
