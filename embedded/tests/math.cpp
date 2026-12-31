#include "../words.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>

template<class W> void test(size_t n, unsigned e, unsigned d, unsigned f) {
    using F=razryad::buffers::Words<W>;
    W a[12],b[12],z[13],r[13],w[49];
    for(auto p:{a,b}) for(size_t i=0;i<n;++i) {
        unsigned x;
        if(scanf("%u",&x)!=1) std::abort();
        p[i]=W(x);
    }
    typename F::Input x{a,n}, y{b,n};
    typename F::Output out{z,n}, rem{r,n}, work{w,4*n}, small{w,4*n-1};
    for(auto& v:z) v=77;
    for(auto& v:r) v=77;
    for(auto& v:w) v=77;
    assert(F::math_words(n)==4*n && F::math_words(SIZE_MAX)==0);
    assert(!F::gcd_into(x,y,out,small) && !F::lcm_into(x,y,out,small));
    assert(!F::pow_into(x,e,out,small) && !F::factorial_into(f,out,small));
    assert(!F::rootrem_into(x,2,out,rem,small));
    assert(!F::rootrem_into(x,2,out,out,work));
    assert(!F::pow_into(x,e,{w+1,n},work) && !F::gcd_into(x,y,{a,n},work));
    auto emit=[&](bool ok,W* v) {
        if(!ok) printf(" err");
        for(size_t i=0;i<n;++i) {
            if(ok) printf(" %u",unsigned(v[i]));
            else assert(v[i]==77);
            v[i]=77;
        }
        assert(v[n]==77 && w[4*n]==77);
    };
    for(auto v:z) assert(v==77);
    emit(F::gcd_into(x,y,out,work),z);
    emit(F::lcm_into(x,y,out,work),z);
    emit(F::pow_into(x,e,out,work),z);
    emit(F::factorial_into(f,out,work),z);
    bool ok=F::rootrem_into(x,d,out,rem,work);
    emit(ok,z); emit(ok,r);
    puts("");
}
int main() {
    unsigned width,n,e,d,f;
    while(scanf("%u%u%u%u%u",&width,&n,&e,&d,&f)==5) {
        assert(n && n<=12);
        if(width==8) test<uint8_t>(n,e,d,f);
        else if(width==16) test<uint16_t>(n,e,d,f);
        else test<uint32_t>(n,e,d,f);
    }
}
