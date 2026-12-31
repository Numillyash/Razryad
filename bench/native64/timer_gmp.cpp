// timer_gmp.cpp - RZ-Q152: GMP comparator for the full W64 desktop bench.
// Replicates timer.cpp exactly: the "op count repeats" header, the
// decimal "a b k l" pair rows, the warm-up pass + timed repeats loop with
// the same asm memory barrier, the total-nanoseconds line, and the
// per-pair result lines recomputed after timing (same result cost
// policy). All 23 operations of run.py are covered with native GMP
// paths on mpz_class: mpz_mul(x,x) for square, mpz_tdiv_qr for divrem,
// mpz_sqrtrem, mpz_rootrem, mpz_gcd, mpz_lcm, mpz_pow_ui, mpz_fac_ui,
// mpz_fib_ui, mpz_bin_uiui, mpz_cmp, plus gmpxx operators for
// add/sub/mul/neg/bitwise/shifts (they lower to the same mpz_* calls).
// Inputs are positive decimal (run.py draw()); neg/bit_not results are
// negative by design and print with the minus sign. Parse happens when
// the pair rows are read, outside the timed region. No Razryad
// includes; requires gmpxx.h (-lgmpxx -lgmp). gmpxx get_mpz_t()
// constness varies across versions, so Pair is passed by non-const
// reference; output and timing policy are unchanged.
#include <gmpxx.h>

#include <chrono>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

struct Pair { mpz_class a, b; unsigned k, l; std::string text; };

std::string fmt(const mpz_class& x) { return x.get_str(); }
std::string fmt(int x) { return std::to_string(x); }
std::string fmt(const std::string& x) { return x; }
template<class T>
std::string fmt(const std::pair<mpz_class, T>& x)
{ return fmt(x.first) + " " + fmt(x.second); }

// Raw-GMP helpers (the ops gmpxx does not name directly). Non-const
// parameters: get_mpz_t() constness varies across gmpxx versions.
static mpz_class gmp_square(mpz_class& x)
{
    mpz_class r;
    mpz_mul(r.get_mpz_t(), x.get_mpz_t(), x.get_mpz_t());
    return r;
}

static std::pair<mpz_class, mpz_class> gmp_divrem(mpz_class& a, mpz_class& b)
{
    mpz_class q, r;
    mpz_tdiv_qr(q.get_mpz_t(), r.get_mpz_t(), a.get_mpz_t(), b.get_mpz_t());
    return {std::move(q), std::move(r)};
}

static mpz_class gmp_gcd(mpz_class& a, mpz_class& b)
{
    mpz_class r;
    mpz_gcd(r.get_mpz_t(), a.get_mpz_t(), b.get_mpz_t());
    return r;
}

static mpz_class gmp_lcm(mpz_class& a, mpz_class& b)
{
    mpz_class r;
    mpz_lcm(r.get_mpz_t(), a.get_mpz_t(), b.get_mpz_t());
    return r;
}

static mpz_class gmp_pow_ui(mpz_class& a, unsigned long e)
{
    mpz_class r;
    mpz_pow_ui(r.get_mpz_t(), a.get_mpz_t(), e);
    return r;
}

static std::pair<mpz_class, mpz_class> gmp_sqrtrem(mpz_class& a)
{
    mpz_class s, r;
    mpz_sqrtrem(s.get_mpz_t(), r.get_mpz_t(), a.get_mpz_t());
    return {std::move(s), std::move(r)};
}

static std::pair<mpz_class, mpz_class> gmp_rootrem(mpz_class& a,
        unsigned long degree)
{
    mpz_class q, r;
    mpz_rootrem(q.get_mpz_t(), r.get_mpz_t(), a.get_mpz_t(), degree);
    return {std::move(q), std::move(r)};
}

static mpz_class gmp_fac_ui(unsigned long n)
{
    mpz_class r;
    mpz_fac_ui(r.get_mpz_t(), n);
    return r;
}

static mpz_class gmp_fib_ui(unsigned long n)
{
    mpz_class r;
    mpz_fib_ui(r.get_mpz_t(), n);
    return r;
}

static mpz_class gmp_bin_uiui(unsigned long n, unsigned long k)
{
    mpz_class r;
    mpz_bin_uiui(r.get_mpz_t(), n, k);
    return r;
}

template<class Fn>
void bench(std::vector<Pair>& data, size_t repeats, Fn fn)
{
    auto pass=[&]{
        for(auto& p:data) {
            const auto v=fn(p);
            asm volatile("" : : "r"(&v) : "memory");
        }
    };
    pass();
    auto start=std::chrono::steady_clock::now();
    for(size_t i=0;i<repeats;++i) pass();
    auto dt=std::chrono::steady_clock::now()-start;
    std::cout<<std::chrono::duration_cast<std::chrono::nanoseconds>(dt).count()<<'\n';
    for(auto& p:data) std::cout<<fmt(fn(p))<<'\n';
}

#define OP(name, expr) if(op==#name){bench(data,repeats,[](Pair& p){return expr;});continue;}

static int compare(const mpz_class& a,const mpz_class& b) {
    const int c=mpz_cmp(a.get_mpz_t(), b.get_mpz_t());
    return (c>0)-(c<0);
}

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
            data.push_back({mpz_class(a,10),mpz_class(b,10),k,l,a});
        }
        OP(add,mpz_class(p.a + p.b))
        OP(sub,mpz_class(p.a - p.b))
        OP(mul,mpz_class(p.a * p.b))
        OP(square,gmp_square(p.a))
        OP(divrem,gmp_divrem(p.a,p.b))
        OP(gcd,gmp_gcd(p.a,p.b))
        OP(lcm,gmp_lcm(p.a,p.b))
        OP(pow,gmp_pow_ui(p.a,p.k))
        OP(sqrtrem,gmp_sqrtrem(p.a))
        OP(rootrem,gmp_rootrem(p.a,p.k))
        OP(cmp,compare(p.a,p.b))
        OP(neg,mpz_class(-p.a))
        OP(bit_and,mpz_class(p.a & p.b))
        OP(bit_or,mpz_class(p.a | p.b))
        OP(bit_xor,mpz_class(p.a ^ p.b))
        OP(bit_not,mpz_class(~p.a))
        OP(shl,mpz_class(p.a << p.k))
        OP(shr,mpz_class(p.a >> p.k))
        OP(factorial,gmp_fac_ui(p.k))
        OP(fib,gmp_fib_ui(p.k))
        OP(binom,gmp_bin_uiui(p.k,p.l))
        OP(parse,mpz_class(p.text,10))
        OP(format,p.a.get_str())
        return 2;
    }
}
