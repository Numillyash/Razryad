#pragma once
#include <cstddef>
#include <cstdint>

namespace razryad::x64 {
inline bool available() {
#if defined(__x86_64__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE)
    return __builtin_cpu_supports("bmi2") && __builtin_cpu_supports("adx");
#else
    return false;
#endif
}

#if defined(__x86_64__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE)
// Output starts zeroed. Each row accumulates x*b[j] + old[j] + carry.
// CF and OF are independent; MULX, MOV, LEA and JRCXZ preserve both.
// The carry into the next word is high(product) + CF + OF.
__attribute__((target("bmi2,adx"),noinline))
inline void product(const uint64_t* a, size_t m, const uint64_t* b,
                    size_t n, uint64_t* out) {
    for (size_t i=0;i<m;++i) {
        const uint64_t* src=b;
        uint64_t* dst=out+i;
        size_t count=n;
        uint64_t lo,hi,prev;
        asm volatile(
            "xor %[prev],%[prev]\n\t"
            "1:\n\t"
            "mulx (%[src]),%[lo],%[hi]\n\t"
            "adcx %[prev],%[lo]\n\t"
            "adox (%[dst]),%[lo]\n\t"
            "mov %[lo],(%[dst])\n\t"
            "mov %[hi],%[prev]\n\t"
            "lea 8(%[src]),%[src]\n\t"
            "lea 8(%[dst]),%[dst]\n\t"
            "lea -1(%%rcx),%%rcx\n\t"
            "jrcxz 2f\n\t"
            "jmp 1b\n\t"
            "2:\n\t"
            "mov $0,%[lo]\n\t"
            "adcx %[lo],%[prev]\n\t"
            "adox %[lo],%[prev]\n\t"
            "mov %[prev],(%[dst])"
            : [src] "+&r"(src), [dst] "+&r"(dst), "+&c"(count),
              [lo] "=&r"(lo), [hi] "=&r"(hi), [prev] "=&r"(prev)
            : "d"(a[i]) : "cc","memory");
    }
}
#endif

inline bool try_product(const uint64_t* a, size_t m, const uint64_t* b,
                        size_t n, uint64_t* out) {
#if defined(__x86_64__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE)
    if (m && n>=8 && available()) {
        product(a,m,b,n,out);
        return true;
    }
#endif
    return false;
}
}
