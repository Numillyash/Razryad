#include <stdint.h>
#include <stddef.h>

void *memcpy(void *d, const void *s, size_t n) {
    for (size_t i=0;i<n;++i) ((uint8_t*)d)[i]=((const uint8_t*)s)[i];
    return d;
}
void *memset(void *d, int c, size_t n) {
    for (size_t i=0;i<n;++i) ((uint8_t*)d)[i]=(uint8_t)c;
    return d;
}
void __aeabi_memclr(void *d,size_t n){memset(d,0,n);}
void __aeabi_memclr4(void *d,size_t n){memset(d,0,n);}
void __aeabi_memcpy(void *d,const void *s,size_t n){memcpy(d,s,n);}
void __aeabi_memcpy4(void *d,const void *s,size_t n){memcpy(d,s,n);}

typedef void (*Init)(void);
extern Init init_begin[], init_end[];
extern unsigned char zero_start[], zero_end[];
static void init(void) {
    memset(zero_start,0,(uintptr_t)zero_end-(uintptr_t)zero_start);
    for(Init* i=init_begin;i!=init_end;i++) (*i)();
}
#ifdef WIDTH
extern int products(void);
int test(void) { init();return products();}
#else
static uint16_t w[WORDS];
#ifdef RUST_CORE
typedef struct { uint16_t words[WORDS]; _Bool negative; } Fixed;
static Fixed a,b,q,r;
extern uint8_t exercise(Fixed*,Fixed*,Fixed*,Fixed*,const uint16_t*);
#else
extern uint8_t exercise(const uint16_t*);
#endif

int test(void) { init();
    w[0] = 3;
    w[WORDS-1] = 0x8000;
#ifdef CONTROL
    w[0]=0;
#endif
#ifdef RUST_CORE
    return exercise(&a,&b,&q,&r,w);
#else
    return exercise(w);
#endif
}
#endif
