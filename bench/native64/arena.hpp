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
            std::vector<W> work(2*n);
            q.resize(n+1);
            r.resize(n);
            std::copy(a.words_.begin()+n,a.words_.end(),r.begin());
            if (Arena::ge(r.data(),b.words_.data(),n)) {
                Arena::sub(r.data(),b.words_.data(),n);
                q[n] = 1;
            }
            Arena::divide(r.data(),a.words_.data(),b.words_.data(),q.data(),n,work.data());
            return {from_words(std::move(q)),from_words(std::move(r))};
        }
