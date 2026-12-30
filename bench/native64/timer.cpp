// Trusted benchmark protocol: op count repeats followed by a b small small.
#include "razryad.hpp"
#include <chrono>
#include <iostream>
using I = razryad::BigInt;
using U = razryad::BigUint;

struct Pair { I a,b; unsigned k,l; std::string text; };
std::string fmt(const I& x){return x.to_string();}
std::string fmt(const U& x){return x.to_string();}
std::string fmt(int x){return std::to_string(x);}
std::string fmt(const std::string& x){return x;}
template<class T> std::string fmt(const std::pair<I,T>& x){return fmt(x.first)+" "+fmt(x.second);}

template<class Fn>
void bench(const std::vector<Pair>& data, size_t repeats, Fn fn) {
    auto pass=[&]{
        for(const auto& p:data) {
            const auto v=fn(p);
            asm volatile("" : : "r"(&v) : "memory");
        }
    };
    pass();
    auto start=std::chrono::steady_clock::now();
    for(size_t i=0;i<repeats;++i) pass();
    auto dt=std::chrono::steady_clock::now()-start;
    std::cout<<std::chrono::duration_cast<std::chrono::nanoseconds>(dt).count()<<'\n';
    for(const auto& p:data) std::cout<<fmt(fn(p))<<'\n';
}

#define OP(name, expr) if(op==#name){bench(data,repeats,[](const Pair& p){return expr;});continue;}
int main(){
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string op;
    size_t count,repeats;
    while(std::cin>>op>>count>>repeats){
        std::vector<Pair> data;
        for(size_t i=0;i<count;++i){
            std::string a,b;
            unsigned k,l;
            if(!(std::cin>>a>>b>>k>>l)) return 1;
            data.push_back({I::parse(a).value(),I::parse(b).value(),k,l,a});
        }
        OP(add,p.a.add(p.b))
        OP(sub,p.a.sub(p.b))
        OP(mul,p.a.mul(p.b))
        OP(square,p.a.square())
        OP(divrem,p.a.divrem(p.b))
        OP(gcd,p.a.gcd(p.b))
        OP(lcm,p.a.lcm(p.b))
        OP(pow,p.a.pow(p.k))
        OP(sqrtrem,p.a.sqrtrem())
        OP(rootrem,p.a.rootrem(p.k))
        OP(cmp,p.a.compare(p.b))
        OP(neg,p.a.neg())
        OP(bit_and,p.a.bit_and(p.b))
        OP(bit_or,p.a.bit_or(p.b))
        OP(bit_xor,p.a.bit_xor(p.b))
        OP(bit_not,p.a.bit_not())
        OP(shl,p.a.shl(p.k))
        OP(shr,p.a.shr(p.k))
        OP(factorial,I::factorial(p.k))
        OP(fib,I::fibonacci(p.k))
        OP(binom,I::binomial(p.k,p.l))
        OP(parse,I::parse(p.text).value())
        OP(format,p.a.to_string())
        return 2;
    }
}
