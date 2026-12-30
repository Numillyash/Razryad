#ifndef RAZRYAD_MAC_HPP
#define RAZRYAD_MAC_HPP
#include <stdint.h>
namespace razryad {
// (B-1)^2 + 2(B-1) = B^2-1, B=65536. No 33rd bit is needed.
inline uint32_t mac16(uint16_t a, uint16_t b, uint16_t cell, uint16_t carry) {
#if defined(__AVR_ATmega328P__) && defined(__AVR_HAVE_MUL__) && defined(__AVR_HAVE_MOVW__) && !defined(RZ_PORTABLE)
    uint32_t result;
    uint8_t zero;
    // Early-clobber outputs: all four inputs must stay live across MUL.
    // The ABI requires r1 to be zero again on leaving the asm block.
    asm (
        "clr %1\n\t"
        "mul %A2,%A3\n\tmovw %A0,r0\n\t"
        "mul %B2,%B3\n\tmovw %C0,r0\n\t"
        "mul %A2,%B3\n\tadd %B0,r0\n\tadc %C0,r1\n\tadc %D0,%1\n\t"
        "mul %B2,%A3\n\tadd %B0,r0\n\tadc %C0,r1\n\tadc %D0,%1\n\t"
        "clr r1\n\t"
        "add %A0,%A4\n\tadc %B0,%B4\n\tadc %C0,%1\n\tadc %D0,%1\n\t"
        "add %A0,%A5\n\tadc %B0,%B5\n\tadc %C0,%1\n\tadc %D0,%1"
        : "=&r"(result), "=&r"(zero)
        : "r"(a), "r"(b), "r"(cell), "r"(carry)
        : "r0", "r1", "cc");
    return result;
#else
    return uint32_t(a)*b + cell + carry;
#endif
}
}
#endif
