// Trusted benchmark protocol. All operands and expected products are W64.
#include "toom.hpp"
#include <chrono>
#include <iostream>

using N = razryad::BigUint;
N read_number() {
    size_t n;
    if (!(std::cin>>n) || n>4096) throw std::invalid_argument("length");
    std::vector<uint64_t> w(n);
    for(auto& x:w) if(!(std::cin>>x)) throw std::invalid_argument("word");
    return N::from_words(std::move(w));
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::cout << razryad::x64::available() << '\n';
    size_t count,reps,mode;
    struct Pair {N a,b,result;};
    while(std::cin>>count>>reps>>mode) {
        std::vector<Pair> pairs;
        for(size_t i=0;i<count;++i)
            pairs.push_back({read_number(),read_number(),read_number()});
        auto pass=[&](bool verify) {
            for(const auto& p:pairs) {
                auto r=mode ? razryad::toom3(p.a,p.b) : p.a.mul(p.b);
                asm volatile("" : : "r"(r.words().data()) : "memory");
                if(verify && r!=p.result) throw std::logic_error("wrong product");
            }
        };
        pass(true);
        const auto start=std::chrono::steady_clock::now();
        for(size_t i=0;i<reps;++i) pass(false);
        auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(
                    std::chrono::steady_clock::now()-start).count();
        std::cout<<ns<<'\n';
    }
}
