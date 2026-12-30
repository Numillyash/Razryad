#include "../cpp/razryad.hpp"
#include <cassert>

using namespace razryad;

template<class F> void expect_domain(F f) {
    try { f(); } catch (const std::domain_error&) { return; }
    assert(false);
}

int main() {
    BigInt x = *BigInt::parse("-17");
    BigInt y(std::move(x));
    assert(x == BigInt{} && x.sign() == 1 && y.to_string() == "-17");
    x = std::move(y);
    assert(y == BigInt{} && y.sign() == 1 && x.to_string() == "-17");
    assert(!BigInt::parse("") && !BigInt::parse(" 1"));
    assert(BigUint::from_words({1, 0, 0}).words().size() == 1);
    expect_domain([&] { x.divrem(y); });
    expect_domain([&] { x.sqrtrem(); });
    expect_domain([&] { x.rootrem(0); });
    expect_domain([&] { x.rootrem(4); });
    assert(x.shr(UINT32_MAX).to_string() == "-1");
    assert(x.neg().shr(UINT32_MAX).is_zero());
    assert(x.rootrem(UINT32_MAX).second.to_string() == "-16");
    assert(x.bit_xor(x).sign() == 1 && x.bit_xor(x).is_zero());
    expect_domain([] { BigUint{}.sub(BigUint::from_words({1})); });
    expect_domain([] { BigUint::factorial(10001); });
}
