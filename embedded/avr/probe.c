/* Simulator only. r24:r25 = untouched SRAM, r22 = status. */
#include <avr/io.h>
#include <stdbool.h>
extern uint8_t __heap_start;
static uint16_t input[WORDS];
#ifdef RUST_CORE
typedef struct { uint16_t words[WORDS]; bool negative; } Fixed;
static Fixed a,b,q,r;
extern uint8_t exercise(Fixed*, Fixed*, Fixed*, Fixed*, const uint16_t*);
#else
extern uint8_t exercise(const uint16_t*);
#endif

int main(void) {
    const uintptr_t start = (uintptr_t)&__heap_start;
    const uintptr_t end = SP;
    for (uintptr_t i=start; i<=end; ++i)
        *(volatile uint8_t*)i = (uint8_t)(PAINT + i);
    input[0] = 3;
    input[WORDS-1] = 0x8000;
#ifdef NEGATIVE_CONTROL
    input[0] = 0; /* Forces failure of the overflow expectation. */
#endif
#ifdef RUST_CORE
    uint8_t status = exercise(&a,&b,&q,&r,input);
#else
    uint8_t status = exercise(input);
#endif
    uintptr_t low = start;
    while (low<=end && *(volatile uint8_t*)low == (uint8_t)(PAINT + low)) ++low;
    uint16_t left = low-start;
    if (SP!=end || left<32 || low>end) status=99;
    asm volatile("movw r24,%A0\n\tmov r22,%1\n\tbreak"
                 : : "r"(left), "r"(status) : "r24","r25","r22","memory");
    for (;;) {}
}
