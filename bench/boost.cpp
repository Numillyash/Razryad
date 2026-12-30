#include <boost/multiprecision/cpp_int.hpp>
#include "external.hpp"

namespace mp = boost::multiprecision;
using N = mp::cpp_int;

void compute(Op op, const N& a, const N& b, unsigned e, N& r, N* rem) {
    switch (op) {
    case Op::Add: r = a + b; break;
    case Op::Sub: r = a - b; break;
    case Op::Mul: r = a * b; break;
    case Op::DivRem: mp::divide_qr(a, b, r, *rem); break;
    case Op::Gcd: r = mp::gcd(a, b); break;
    case Op::Lcm: r = mp::lcm(a, b); break;
    case Op::Pow: r = mp::pow(a, e); break;
    }
}

int main() {
    benchmark<N>([](const std::string& s) { return N(s); }, compute,
                 [](const N& x) { return x.str(); });
}
