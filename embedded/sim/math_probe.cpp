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
static W a[N],b[N],z[N],rem[N],work[4*N];

static bool equals(const W* p,uint32_t expected) {
    for(size_t i=0;i<N;++i) {
        if(p[i]!=W(expected)) return false;
        expected=(expected>>1)>>(WIDTH-1);
    }
    return true;
}

#ifdef __AVR__
__attribute__((noclone))
#endif
static __attribute__((noinline)) int check(W* a,W* b,W* z,W* rem,W* work) {
    const F::Input x{a,N},y{b,N};
    F::Output out{z,N},scratch{work,4*N};
    a[0]=84;
    b[0]=30;
    if(!F::gcd_into(x,y,out,scratch) || !equals(z,6)) return 3;
    if(!F::lcm_into(x,y,out,scratch) || !equals(z,420)) return 4;
    if(!F::factorial_into(12,out,scratch) || !equals(z,479001600UL)) return 5;
    if(F::factorial_into(35,out,scratch) || !equals(z,479001600UL)) return 6;
    a[0]=3;
    if(!F::pow_into(x,60,out,scratch)) return 7;
    ++z[0]; // 3^60 ends in 0xb1, no carry.
    if(!F::rootrem_into({z,N},3,{a,N},{rem,N},scratch)) return 8;
#ifdef CONTROL
    rem[0]^=1;
#endif
    return equals(a,3486784401UL) && equals(rem,1) ? 0 : 2;
}
extern "C" int products() { return check(a,b,z,rem,work); }
#ifdef __AVR__
extern "C" uint8_t exercise(const uint16_t*) { return uint8_t(products()); }
#endif
