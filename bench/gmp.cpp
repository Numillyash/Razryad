#include <gmpxx.h>
#include "external.hpp"

using N = mpz_class;

void compute(Op op, const N& a, const N& b, unsigned e, N& result, N* rem) {
    auto x = a.get_mpz_t(), y = b.get_mpz_t();
    auto r = result.get_mpz_t();
    switch (op) {
    case Op::Add: mpz_add(r, x, y); break;
    case Op::Sub: mpz_sub(r, x, y); break;
    case Op::Mul: mpz_mul(r, x, y); break;
    case Op::DivRem: mpz_tdiv_qr(r, rem->get_mpz_t(), x, y); break;
    case Op::Gcd: mpz_gcd(r, x, y); break;
    case Op::Lcm: mpz_lcm(r, x, y); break;
    case Op::Pow: mpz_pow_ui(r, x, e); break;
    }
}

int main() {
    benchmark<N>([](const std::string& s) { return N(s, 10); }, compute,
                 [](const N& x) { return x.get_str(); });
}
