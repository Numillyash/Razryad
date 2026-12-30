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
