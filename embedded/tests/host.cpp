#include "../fixed.hpp"
#include <cstdio>
#include <cstdlib>

template<size_t N> void run() {
    using F = razryad::Fixed<N>;
    F a,b,x,y;
    uint16_t words[N+1]={};
    auto read = [&](F& v) {
        unsigned neg,t;
        if (scanf("%u",&neg)!=1) return false;
        for (size_t i=0;i<N;i++) {
            if (scanf("%u",&t)!=1) abort();
            words[i]=t;
        }
        if (!v.load(words,N,neg!=0)) abort();
        return true;
    };
    auto print = [](const F& v) {
        printf(" %d",int(v.negative()));
        for (size_t i=0;i<N;i++) printf(" %u",unsigned(v.word(i)));
    };
    while(read(a)) {
        if (!read(b)) abort();
        if (a.add(b,a) || a.sub(b,b) || a.mul(b,x,x) || a.mul(b,b,y) ||
            a.divrem(b,x,x) || a.divrem(b,x,a)) abort();
        x=a;
        if (x.load(words,N+1,false) || x.compare(a)) abort();
        printf("%d",a.compare(b));
        printf(" %d",int(a.add(b,x))); print(x);
        x=a;
        printf(" %d",int(a.sub(b,x))); print(x);
        x=a;
        printf(" %d",int(a.mul(b,x,y))); print(x);
        x=a; y=b;
        printf(" %d",int(a.divrem(b,x,y))); print(x); print(y);
        unsigned shift, e;
        if(scanf("%u%u",&shift,&e)!=2) abort();
        F w[3];
        if(a.gcd(b,x,x) || a.rootrem(3,x,x,w) || a.pow(2,w[0],w) || a.lcm(b,w[1],w)) abort();
        for(unsigned op=0;op<10;++op) {
            x=a; y=b;
            bool ok=false;
            switch(op) {
                case 0: ok=a.bit_and(b,x);break;
                case 1: ok=a.bit_or(b,x);break;
                case 2: ok=a.bit_xor(b,x);break;
                case 3: ok=a.bit_not(x);break;
                case 4: ok=a.shl(shift,x);break;
                case 5: ok=a.shr(shift,x);break;
                case 6: ok=a.gcd(b,x,y);break;
                case 7: ok=a.lcm(b,x,w);break;
                case 8: ok=a.pow(e,x,w);break;
                case 9: ok=a.rootrem(e,x,y,w);break;
            }
            printf(" %d",int(ok)); print(x); if(op==9) print(y);
        }
        puts("");
    }
}
int main(int argc,char** argv){
    if(argc!=2) return 1;
    switch(atoi(argv[1])){
        case 1: run<1>(); break;
        case 8: run<8>(); break;
        case 32: run<32>(); break;
        case 128: run<128>(); break;
        default: return 1;
    }
}
