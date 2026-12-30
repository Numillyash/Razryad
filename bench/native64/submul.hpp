#pragma once
#include <cstddef>
#include <cstdint>
namespace razryad::x64 {
#if defined(__x86_64__) && defined(__GNUC__) && !defined(RAZRYAD_PORTABLE) && !defined(RZ_NO_SUBMUL)
// Subtraction by complementation: U - qV = ~(~U + qV) modulo B^n.
// The carry out of ~U + qV is exactly the word to borrow from U[n].
// NOT and MOV leave CF and OF intact between MULX/ADCX/ADOX iterations.
__attribute__((target("bmi2,adx"),noinline))
inline uint64_t submul(uint64_t q, const uint64_t* src, uint64_t* dst, size_t count) {
    uint64_t lo,hi,prev,cell;
    asm volatile(
        "xor %[prev],%[prev]\n\t"
        "1:\n\t"
        "mulx (%[src]),%[lo],%[hi]\n\t"
        "mov (%[dst]),%[cell]\n\t"
        "not %[cell]\n\t"
        "adcx %[prev],%[lo]\n\t"
        "adox %[cell],%[lo]\n\t"
        "not %[lo]\n\t"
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
        "adox %[lo],%[prev]"
        : [src] "+&r"(src), [dst] "+&r"(dst), "+&c"(count),
          [lo] "=&r"(lo), [hi] "=&r"(hi), [prev] "=&r"(prev), [cell] "=&r"(cell)
        : "d"(q) : "cc","memory");
    return prev;
}
#endif
}
