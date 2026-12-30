#include "../../cpp/karatsuba.hpp"
#include "../../cpp/razryad.hpp"
#include <chrono>
#include <charconv>
#include <iostream>
#include <stdexcept>
#include <vector>

using namespace std;
using razryad::BigUint;

template<class W> vector<W> read_words(size_t n) {
    string s;
    if (!(cin>>s) || s.size()!=n*2*sizeof(W)) throw runtime_error("bad input");
    vector<W> words(n);
    const char* end=s.data()+s.size();
    for(auto& w:words) {
        auto first=end-2*sizeof(W);
        auto parsed=from_chars(first,end,w,16);
        if(parsed.ec!=errc{} || parsed.ptr!=end) throw runtime_error("bad hex");
        end=first;
    }
    return words;
}

template<class Fn> void time_pass(Fn pass,size_t reps) {
    pass(true);
    const auto start=chrono::steady_clock::now();
    for(size_t i=0;i<reps;++i) pass(false);
    const auto elapsed=chrono::steady_clock::now()-start;
    cout<<chrono::duration_cast<chrono::nanoseconds>(elapsed).count()<<'\n';
}

template<class W,class D>
void run(size_t n,size_t leaf,size_t count,size_t reps,int mode) {
    struct Pair {vector<W> a,b,expected;};
    vector<Pair> pairs;
    while(count--) pairs.push_back({read_words<W>(n),read_words<W>(n),read_words<W>(2*n)});
    size_t size=razryad::desktop::work(n,leaf);
    vector<W> out(2*n),tmp(size);
    time_pass([&](bool check){
        for(const auto& p:pairs){
            auto calculate=[&](vector<W>& r,vector<W>& scratch){
                razryad::desktop::multi<W,D>(p.a.data(),p.b.data(),r.data(),n,scratch.data(),leaf);
                asm volatile("" : : "r"(r.data()) : "memory");
                if(check && r!=p.expected) throw runtime_error("product mismatch");
            };
            if(mode==0) calculate(out,tmp);
            else {vector<W> v(2*n),s(size); calculate(v,s);}
        }
    },reps);
}

void objects(size_t n,size_t leaf,size_t count,size_t reps,int mode) {
    struct Pair {BigUint a,b,expected;};
    vector<Pair> pairs;
    while(count--) {
        auto read=[](size_t k){return BigUint::from_words(read_words<uint32_t>(k));};
        pairs.push_back({read(n),read(n),read(2*n)});
        if(pairs.back().a.words().size()!=n || pairs.back().b.words().size()!=n)
            throw runtime_error("noncanonical input");
    }
    auto calculate=[&](const Pair& p){
        if(mode==2) return p.a.mul(p.b);
        if(mode==3) return razryad::desktop::mul32(p.a,p.b,leaf);
        return razryad::desktop::mul64(p.a,p.b,leaf);
    };
    time_pass([&](bool check){
        for(const auto& p:pairs) {
            auto result=calculate(p);
            asm volatile("" : : "r"(result.words().data()) : "memory");
            if(check && result!=p.expected) throw runtime_error("object mismatch");
        }
    },reps);
}

int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    size_t width,n,leaf,count,reps,mode;
    while(cin>>width>>n>>leaf>>count>>reps>>mode){
        if(mode>=2) objects(n,leaf,count,reps,mode);
        else if(width==32) run<uint32_t,uint64_t>(n,leaf,count,reps,mode);
        else run<uint64_t,unsigned __int128>(n,leaf,count,reps,mode);
    }
}
