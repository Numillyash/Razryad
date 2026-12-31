#pragma once
#include <cstddef>
#include <cstdint>
#if defined(__x86_64__) && defined(__clang__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE)
#include <cpuid.h>
#endif

namespace razryad::x64 {
// Caller guarantees d!=0 and hi<d. These are precisely the DIVQ conditions
// for a representable one-word quotient.
inline uint64_t divide_word(uint64_t hi, uint64_t lo, uint64_t d, uint64_t& rem) {
#if defined(__x86_64__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE) && !defined(RZ_NO_DIVQ)
    asm("divq %2" : "+a"(lo), "+d"(hi) : "r"(d) : "cc");
    rem = hi;
    return lo;
#else
    const __uint128_t z = (__uint128_t(hi) << 64) | lo;
    rem = uint64_t(z % d);
    return uint64_t(z / d);
#endif
}

inline uint64_t estimate(uint64_t hi, uint64_t lo, uint64_t top) {
    if (hi >= top) return UINT64_MAX;
    uint64_t unused;
    return divide_word(hi, lo, top, unused);
}
inline bool available() {
#if defined(__x86_64__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE)
#ifdef __clang__
    // Older Clang rejects "adx" in __builtin_cpu_supports.
    static const bool supported = [] {
        unsigned a,b,c,d;
        constexpr unsigned mask=(1u<<8)|(1u<<19); // BMI2 and ADX, leaf 7 EBX
        return __get_cpuid_count(7,0,&a,&b,&c,&d) && (b&mask)==mask;
    }();
    return supported;
#else
    return __builtin_cpu_supports("bmi2") && __builtin_cpu_supports("adx");
#endif
#else
    return false;
#endif
}

#if defined(__x86_64__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE)
// Output starts zeroed. Each row accumulates x*b[j] + old[j] + carry.
// CF and OF are independent; MULX, MOV, LEA and JRCXZ preserve both.
// The carry into the next word is high(product) + CF + OF.
// One nonempty row. Its final carry word must be unused.
__attribute__((target("bmi2,adx"),always_inline))
inline void row(uint64_t x,const uint64_t* src,size_t count,uint64_t* dst) {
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
            : "d"(x) : "cc","memory");
}

__attribute__((target("bmi2,adx"),noinline))
inline void product(const uint64_t* a, size_t m, const uint64_t* b,
                    size_t n, uint64_t* out) {
    for (size_t i=0;i<m;++i) row(a[i],b,n,out+i);
}

// Only the upper triangle: (i,j) with j>i maps to word i+j.
// Doubling and diagonal terms are handled by the shared square routine.
__attribute__((target("bmi2,adx"),noinline))
inline void triangle(const uint64_t* a,size_t n,uint64_t* out) {
    for (size_t i=0;i+1<n;++i) row(a[i],a+i+1,n-i-1,out+2*i+1);
}
#endif

inline bool try_triangle(const uint64_t* a,size_t n,uint64_t* out) {
    (void)a; (void)n; (void)out;
#if defined(__x86_64__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE)
#ifndef RZ_NO_TRIANGLE
    if (n>=8 && available()) {
        triangle(a,n,out);
        return true;
    }
#endif
#endif
    return false;
}

inline bool try_product(const uint64_t* a, size_t m, const uint64_t* b,
                        size_t n, uint64_t* out) {
    (void)a; (void)m; (void)b; (void)n; (void)out;
#if defined(__x86_64__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE)
    if (m && n>=8 && available()) {
        product(a,m,b,n,out);
        return true;
    }
#endif
    return false;
}
}
