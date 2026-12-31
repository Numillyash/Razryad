#include "../words.hpp"
#include <cassert>
#include <cstdlib>
#include <initializer_list>
#include <cstdio>
using namespace razryad::buffers;

template<class W> void run(size_t n,size_t k) {
    using F=Words<W>;
    W a[32],b[32],z[65],r[33];
    for (auto p : {a,b}) for(size_t i=0;i<n;++i) {
        unsigned x;
        if(scanf("%u",&x)!=1) abort();
        p[i]=W(x);
    }
    typename F::Input x{a,n}, y{b,n};
    typename F::Output dst{z,n};
    auto print=[](W* v,size_t m){for(size_t i=0;i<m;++i) printf(" %u",unsigned(v[i]));};
    int c=0;
    for(auto& t:z) t=77;
    for(auto& t:r) t=77;
    assert(!F::add_into(x,y,dst) && !F::mul_into(x,y,{z,2*n-1}));
    assert(!F::divrem_into(x,y,dst,{r,n-1}) && !F::divrem_into(x,y,dst,dst));
    assert(!F::shift_into(x,k,true,{a,n}) && !F::not_into(x,{nullptr,n}));
    assert(!F::mul_into(x,y,{z,SIZE_MAX}));
    for(auto t:z) assert(t==77);
    for(auto t:r) assert(t==77);
    assert(F::compare(x,y,c));
    printf("%d",c);
    assert(F::add_into(x,y,{z,n+1}));
    print(z,n+1);
    if(c<0) assert(!F::sub_into(x,y,dst));
    assert(F::sub_into(c<0?y:x,c<0?x:y,dst));
    print(z,n);
    for(auto op:{Logic::And,Logic::Or,Logic::Xor}) {
        assert(F::logic_into(x,y,op,dst));
        print(z,n);
    }
    assert(F::not_into(x,dst)); print(z,n);
    for(bool left:{true,false}) {
        assert(F::shift_into(x,k,left,dst)); print(z,n);
    }
    assert(F::mul_into(x,y,{z,2*n})); print(z,2*n);
    assert(z[2*n]==77);
    // Divide the full product as well as the original input.
    W q[64];
    if(F::divrem_into({z,2*n},y,{q,2*n},{r,n})) {
        for(size_t i=0;i<n;++i) assert(q[i]==a[i] && !q[i+n] && !r[i]);
        assert(F::divrem_into(x,y,dst,{r,n}));
        print(z,n); print(r,n);
    } else {
        for(size_t i=0;i<n;++i) assert(!b[i] && r[i]==77);
        printf(" zero");
    }
    assert(r[n]==77);
    puts("");
}
int main(){
    unsigned w,n,k;
    while(scanf("%u%u%u",&w,&n,&k)==3) {
        assert(n && n<=32);
        if(w==8) run<uint8_t>(n,k);
        else if(w==16) run<uint16_t>(n,k);
        else run<uint32_t>(n,k);
    }
}
