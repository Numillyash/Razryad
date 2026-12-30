// Inside W64 BigInt. Batch approximate Euclidean quotients, but accept
// only exact nonnegative full-vector updates that strictly decrease b.
private:
    using Magnitude = std::vector<std::uint64_t>;
    struct Matrix {
        std::int64_t a=1,b=0,c=0,d=1;
    };

    static bool batch_gcd(const Magnitude& u,const Magnitude& v,
                          Magnitude& first,Magnitude& second) {
        const size_t n=u.size();
        if (n-v.size()>1 || n<2) return false;
        const unsigned shift=__builtin_clzll(u.back());
        auto prefix=[&](const Magnitude& x) {
            const std::uint64_t top = x.size()==n ? x.back() : 0;
            return (top<<shift) | (shift ? x[n-2]>>(64-shift) : 0);
        };
        auto x=prefix(u), y=prefix(v);
        Matrix m;
        constexpr std::int64_t limit=(std::int64_t(1)<<30)-1;
        while (y >= (std::uint64_t(1)<<33)) {
            const auto q=std::int64_t(x/y);
            // q < 2^31, |coeff| < 2^30: the next row fits signed 64 bits.
            const auto c=m.a-q*m.c, d=m.b-q*m.d;
            if (c < -limit || c > limit || d < -limit || d > limit) break;
            m={m.c,m.d,c,d};
            const auto r=x%y;
            x=y;
            y=r;
        }
        if (!m.b) return false;
        first.resize(n);
        second.resize(n);
        __int128_t h=0,k=0;
        for (size_t i=0;i<n;++i) {
            // All signed products and sums are below 2^96 in magnitude.
            const __int128_t a=u[i], b=i<v.size() ? v[i] : 0;
            h+=a*m.a+b*m.b;
            k+=a*m.c+b*m.d;
            first[i]=std::uint64_t(h);
            second[i]=std::uint64_t(k);
            // The high signed half is floor(value / 2^64), not truncation.
            static_assert((__int128_t(-1) >> 64) == -1, "arithmetic shift required");
            h >>= 64;
            k >>= 64;
        }
        if (h || k) return false;
        words::trim(first);
        words::trim(second);
        return !first.empty() && words::cmp(first,second)>=0 &&
               words::cmp(first,u)<=0 && words::cmp(second,v)<0;
    }

public:
    BigInt gcd_lehmer(const BigInt& other) const {
        auto u=mag_.words(), v=other.mag_.words();
        if (words::cmp(u,v)<0) u.swap(v);
        Magnitude first,second;
        // An exact division is preferable for a very small second operand.
        while (!v.empty() && u.size()>2) {
            if (batch_gcd(u,v,first,second)) {
                u.swap(first);
                v.swap(second);
            } else {
                words::divmod_words(u,v,first,second);
                u.swap(v);
                v.swap(second);
            }
        }
        auto x=from_biguint(BigUint::from_words(std::move(u)));
        if (v.empty()) return x;
        return x.gcd_binary(from_biguint(BigUint::from_words(std::move(v))));
    }

    BigInt gcd(const BigInt& other) const {
#if defined(RZ_BINARY_GCD)
        return gcd_binary(other);
#else
        if (mag_ == other.mag_) return from_biguint(mag_);
        if (mag_.words().size()<4 || other.mag_.words().size()<4)
            return gcd_binary(other);
        return gcd_lehmer(other);
#endif
    }
