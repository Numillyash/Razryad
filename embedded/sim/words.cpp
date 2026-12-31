// Identical 128-bit input capacity on AVR, Cortex-M0+ and RV32IMC.
#include "../words.hpp"
#if WIDTH == 8
using W=uint8_t;
#elif WIDTH == 16
using W=uint16_t;
#else
using W=uint32_t;
#endif
using F=razryad::buffers::Words<W>;
constexpr size_t N=128/WIDTH;
static W a[N], b[N], p[2*N], q[2*N], r[N];

#ifdef __AVR__
__attribute__((noclone))
#endif
static __attribute__((noinline)) int check(W* a,W* b,W* p,W* q,W* r) {
    for(size_t i=0;i<N;++i) {
        a[i]=W(~W(0));
        b[i]=W(17+i);
    }
    const F::Input x{a,N},y{b,N};
    int c=0;
    if(!F::compare(x,y,c) || c!=1 || !F::add_into(x,y,{q,N+1}) ||
       q[N]!=1 || q[0]!=16) return 1;
    if(!F::sub_into(x,y,{q,N}) || !F::not_into(y,{r,N})) return 3;
    for(size_t i=0;i<N;++i) if(q[i]!=r[i]) return 4;
    if(!F::logic_into(x,y,razryad::buffers::Logic::Xor,{q,N})) return 5;
    for(size_t i=0;i<N;++i) if(q[i]!=r[i]) return 6;
    if(!F::shift_into(x,WIDTH+1,true,{q,N}) || q[0] || q[1]!=W(~W(1))) return 7;
    if(!F::mul_into(x,y,{p,2*N}) || !F::divrem_into({p,2*N},y,{q,2*N},{r,N})) return 8;
#ifdef CONTROL
    q[0]^=1;
#endif
    for(size_t i=0;i<N;++i) if(q[i]!=a[i] || q[i+N] || r[i]) return 2;
    return 0;
}
extern "C" int products() { return check(a,b,p,q,r); }
#ifdef __AVR__
extern "C" uint8_t exercise(const uint16_t*) { return uint8_t(products()); }
#endif
