.section .text.start,"ax"
.global _start
#ifdef __arm__
.syntax unified
.thumb
.thumb_func
_start:
    bl test
    bkpt #42
    b .
#else
_start:
    li sp, 0x3fcdf000
    call test
    # RISC-V semihosting SYS_EXIT_EXTENDED, status offset avoids false pass.
    addi sp,sp,-16
    li t0,0x20026
    sw t0,0(sp)
    addi a0,a0,64
    sw a0,4(sp)
    mv a1,sp
    li a0,0x20
    .balign 16
    .option push
    .option norvc
    slli zero,zero,31
    ebreak
    srai zero,zero,7
    .option pop
1:  j 1b
#endif
