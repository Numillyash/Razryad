    // Experimental fixed-width W64 interface. Counts are words, not bytes.
    struct Input { const std::uint64_t* data; size_t size; };
    struct Output { std::uint64_t* data; size_t size; };

    static size_t workspace_words(size_t n) noexcept {
        return n && n <= SIZE_MAX / (2*sizeof(std::uint64_t)) ? 2*n : 0;
    }

private:
    static bool valid_buffers(Input a, Input b, Output x, Output y, Output z) noexcept {
        const Input ranges[] = {a,b,{x.data,x.size},{y.data,y.size},{z.data,z.size}};
        for (size_t i=0; i<5; ++i) {
            const auto p = reinterpret_cast<std::uintptr_t>(ranges[i].data);
            if (!ranges[i].size) continue;
            if (!p || p % alignof(std::uint64_t) ||
                ranges[i].size > (UINTPTR_MAX-p)/sizeof(std::uint64_t)) return false;
            if (i < 2) continue; // read-only inputs may alias
            for (size_t j=0; j<i; ++j) {
                const auto t = reinterpret_cast<std::uintptr_t>(ranges[j].data);
                if (ranges[j].size && p < t + ranges[j].size*8 && t < p + ranges[i].size*8)
                    return false;
            }
        }
        return true;
    }

public:
    static bool mul_into(Input a, Input b, Output out, Output work) noexcept {
        const size_t count = workspace_words(b.size);
        if (!count || a.size != b.size || out.size < count || work.size < count ||
            !valid_buffers(a,b,out,work,{nullptr,0})) return false;
        desktop::multi<std::uint64_t,__uint128_t>(a.data,b.data,out.data,b.size,work.data,24);
        return true;
    }

    static bool divrem_into(Input a, Input b, Output quotient, Output remainder, Output tmp) noexcept {
        const size_t n = b.size, count = workspace_words(n);
        if (!count || a.size < n || a.size > count || quotient.size <= n ||
            remainder.size < n || tmp.size < count || !valid_buffers(a,b,quotient,remainder,tmp) ||
            !(b.data[n-1] >> 63)) return false;
        auto q = quotient.data;
        auto r = remainder.data;
        std::fill_n(q,n+1,0);
        std::fill_n(r,n,0);
        if (n == 1) {
            const auto x = __uint128_t(a.data[0]) | (a.size == 2 ? __uint128_t(a.data[1]) << 64 : 0);
            const auto d = x / b.data[0];
            q[0] = std::uint64_t(d);
            q[1] = std::uint64_t(d >> 64);
            r[0] = std::uint64_t(x % b.data[0]);
            return true;
        }
        using W = std::uint64_t;
        struct Arena {
            static bool ge(const W* x, const W* y, size_t m) {
                return !std::lexicographical_compare(
                    std::make_reverse_iterator(x+m), std::make_reverse_iterator(x),
                    std::make_reverse_iterator(y+m), std::make_reverse_iterator(y));
            }
            static W sub(W* x, const W* y, size_t m) {
                W borrow = 0;
                for (size_t i=0; i<m; ++i) {
                    auto d = __uint128_t(x[i]) - y[i] - borrow;
                    x[i] = W(d);
                    borrow = W(d >> 127);
                }
                return borrow;
            }
            static W add(W* out, const W* x, const W* y, size_t m) {
                W carry = 0;
                for (size_t i=0; i<m; ++i) {
                    auto z = __uint128_t(x[i]) + y[i] + carry;
                    out[i] = W(z);
                    carry = W(z >> 64);
                }
                return carry;
            }
            // (r,lo) / v, r < v. q and r have n words, work has 2n.
            static void divide(W* r, const W* lo, const W* v, W* q, size_t n, W* work) {
                if (n <= LEAF || n % 2) {
                    W* u = work;
                    std::copy_n(lo,n,u);
                    std::copy_n(r,n,u+n);
                    const size_t digits = n;
                    // KNUTH
                    std::copy_n(u,n,r);
                    return;
                }
                const auto h = n/2;
                for (size_t offset : {h, size_t(0)}) {
                    W* d = q + offset;
                    W extra = 0;
                    if (ge(r+h,v+h,h)) {
                        // Equal upper blocks: cap the estimate at B-1.
                        std::fill_n(d,h,UINT64_MAX);
                        extra = add(r+h,r,v+h,h);
                    } else {
                        divide(r+h,r,v+h,d,h,work);
                    }
                    std::copy_n(lo+offset,h,r);
                    // Child is done: reuse its space for product + Karatsuba.
                    desktop::multi<W,__uint128_t>(d,v,work,h,work+n,24);
                    bool negative = sub(r,work,n) > extra;
                    while (negative) {
                        size_t i = 0;
                        while (d[i]-- == 0) ++i;
                        negative = !add(r,r,v,n);
                    }
                }
            }
        };
        std::copy_n(a.data+n,a.size-n,r);
        if (Arena::ge(r,b.data,n)) {
            Arena::sub(r,b.data,n);
            q[n] = 1;
        }
        Arena::divide(r,a.data,b.data,q,n,tmp.data);
        return true;
    }
