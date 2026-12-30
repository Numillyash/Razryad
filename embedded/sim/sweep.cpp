#include "multi.hpp"
#include "cases.h"

static uint16_t result[2*N], work[2*N-16];
#ifdef __arm__
extern "C" __attribute__((noinline)) void stamp() {
    asm volatile("nop" ::: "memory");
}
#else
static uint32_t counter() {
    uint32_t v;
    asm volatile("rdinstret %0" : "=r"(v) :: "memory");
    return v;
}
static void report(uint32_t v) {
    char msg[]="RZ:00000000\n";
    for (unsigned i=0;i<8;i++) { msg[10-i]="0123456789abcdef"[v&15]; v>>=4; }
    register unsigned op asm("a0") = 4;
    register char* buf asm("a1") = msg;
    asm volatile(".balign 16\n.option push\n.option norvc\nslli zero,zero,31\nebreak\nsrai zero,zero,7\n.option pop"
                 : "+r"(op),"+r"(buf) :: "memory");
}
extern "C" __attribute__((noinline)) uint32_t stamp() {return counter();}
#endif

// Each row contains two operands and the Python reference, all little endian.
// The same compiled function handles every leaf size, including no splits.
extern "C" int products() {
#ifndef __arm__
    uint32_t t0,t1;
    asm volatile("rdinstret %0\n.rept 100\nnop\n.endr\nrdinstret %1"
                 : "=&r"(t0), "=&r"(t1) :: "memory");
    report(t1-t0);
#endif
    for (const auto& pair : cases) {
        for (size_t leaf = 8; leaf <= N; leaf *= 2) {
#ifdef __arm__
            stamp();
#else
            uint32_t start = stamp();
#endif
            multi(pair, pair+N, result, N, work, leaf);
#ifdef __arm__
            stamp();
#else
            uint32_t end = stamp();
            report(start);
            report(end);
#endif
            for(size_t i=0;i<2*N;++i)
                if(result[i]!=pair[2*N+i]) return 15;
        }
    }
    return 0;
}
