// Compiled after the allocation counter from bz_alloc.cpp.
#include <cassert>
using U = razryad::BigUint;
using W = std::uint64_t;
using Buffer = std::vector<W>;

int main() {
    constexpr W sentinel = 0xdeadbeefdeadbeefULL;
    assert(!U::workspace_words(0) && !U::workspace_words(SIZE_MAX));
    size_t n;
    while (std::cin >> n) {
        Buffer a(2*n), b(n);
        for (auto& x : a) std::cin >> x;
        for (auto& x : b) std::cin >> x;
        assert(std::cin && U::workspace_words(n) == 2*n);
        Buffer q(n+3,sentinel), r(n+2,sentinel), w(2*n+2,sentinel), p(2*n+2,sentinel);
        auto out = [](Buffer& v) { return U::Output{v.data()+1,v.size()-2}; };
        auto small = [&](Buffer& v) { auto z = out(v); --z.size; return z; };
        U::Input x{a.data(),2*n}, y{b.data(),n}, low{a.data(),n};
        const auto untouched = [](const Buffer& v) {
            for (auto x : v) assert(x == 0xdeadbeefdeadbeefULL);
        };
        {
            Window measure;
            assert(!U::divrem_into(x,y,small(q),out(r),out(w)));
            assert(!U::divrem_into(x,y,out(q),small(r),out(w)));
            assert(!U::divrem_into(x,y,out(q),out(r),small(w)));
            assert(!U::divrem_into(x,y,out(q),out(r),{a.data(),2*n}));
            assert(!U::divrem_into(x,y,out(q),{q.data()+2,n},out(w)));
            assert(!U::divrem_into(x,{nullptr,n},out(q),out(r),out(w)));
            assert(!U::mul_into(low,y,small(p),out(w)));
            assert(!U::mul_into(low,y,out(p),small(w)));
            assert(!U::mul_into(low,y,out(p),out(p)));
            b.back() ^= W(1)<<63;
            assert(!U::divrem_into(x,y,out(q),out(r),out(w)));
            b.back() ^= W(1)<<63;
            untouched(q); untouched(r); untouched(w); untouched(p);
            assert(U::mul_into(low,y,out(p),out(w)));
            assert(U::divrem_into(x,y,out(q),out(r),out(w)));
        }
        assert(!g_calls);
        for (auto v : {&p,&q,&r,&w}) {
            assert(v->front()==sentinel && v->back()==sentinel);
            if (v!=&w) for (size_t i=1; i+1<v->size(); ++i) std::cout << (*v)[i] << ' ';
        }
        std::cout << '\n';
    }
}
