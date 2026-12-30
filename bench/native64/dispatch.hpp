    // W64 words; 0 means use the existing rectangular schoolbook path.
    static size_t karatsuba_size(size_t a, size_t b) {
        const size_t n = std::max(a,b);
        if (n < 48 || n > 512 || n-std::min(a,b) > n/16) return 0;
        size_t unit = 1;
        while (n > 24*unit) unit *= 2;
        const size_t padded = (n+unit-1)/unit*unit;
        if (n < 64 && (a != b || padded != n)) return 0;
        return padded;
    }

    BigUint mul(const BigUint& other) const {
        const size_t n = karatsuba_size(words_.size(), other.words_.size());
        if (!n) return mul_school(other);
        // Keep the output separate. Only copy inputs that need zero extension.
        const size_t work = desktop::work(n,24);
        std::vector<std::uint64_t> tmp(work + (words_.size()!=n ? n : 0)
                                          + (other.words_.size()!=n ? n : 0));
        auto next = tmp.data()+work;
        auto pad = [&](const std::vector<std::uint64_t>& x) -> const std::uint64_t* {
            if (x.size()==n) return x.data();
            auto dst = next;
            std::copy(x.begin(),x.end(),dst);
            next += n;
            return dst;
        };
        auto a = pad(words_);
        auto b = pad(other.words_);
        std::vector<std::uint64_t> result(2*n);
        desktop::multi<std::uint64_t,__uint128_t>(a,b,result.data(),n,tmp.data(),24);
        return from_words(std::move(result));
    }
