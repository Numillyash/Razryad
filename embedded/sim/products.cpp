#include "kara.hpp"
#if WIDTH == 8
using W=uint8_t; using D=uint16_t;
#elif WIDTH == 32
using W=uint32_t; using D=uint64_t;
#else
using W=uint16_t; using D=uint32_t;
#endif
#include "vectors.h"
static W out[2*N];
// Both images use the same loop; only this flash byte changes.
static const uint8_t repeat_count = REPS;
#if WIDTH == 17
static W scratch[6*N];
#endif

__attribute__((noinline)) static void multiply(const W* a,const W* b) {
#if WIDTH == 17
    kara(a,b,out,N,scratch);
#else
    for(size_t i=0;i<2*N;++i) out[i]=0;
    for(size_t i=0;i<N;++i){
        D carry=0;
        for(size_t j=0;j<N;++j){
            const D t=D(a[i])*D(b[j])+out[i+j]+carry;
            out[i+j]=W(t);
            carry=t>>WIDTH;
        }
        out[i+N]=W(carry);
    }
#endif
}

extern "C" int products() {
    for(const auto& row:inputs){
        const unsigned repeats = *static_cast<const volatile uint8_t*>(&repeat_count);
        for(unsigned i=0;i<repeats;++i){
            multiply(row,row+N);
            asm volatile("" : : "r"(out) : "memory");
        }
        for(size_t i=0;i<2*N;++i) if(out[i]!=row[2*N+i]) return 15;
    }
    return 0;
}
