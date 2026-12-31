#include "../cpp/razryad.hpp"
#include <cassert>

using namespace razryad;

template<class F> void expect_domain(F f) {
    try { f(); } catch (const std::domain_error&) { return; }
    assert(false);
}

int main() {
    using E = BigInt::Encoding;
    auto raw = BigInt::from_hex("-0X0081").value();
    assert(raw.to_hex() == "-81");
    assert(!raw.to_raw(E::UnsignedBE) && !raw.to_raw(E::SignedBE,1));
    const std::vector<std::uint8_t> le = {127,255,255,255};
    assert(raw.to_raw(E::SignedLE,4).value() == le);
    assert(BigInt::from_raw(le.data(),le.size(),E::SignedLE).value() == raw);
    assert(!BigInt::from_hex("+1") && !BigInt::from_hex("0x"));
    assert(BigInt::from_hex("-00")->to_hex() == "0");
    for (auto text : {"0", "-1", "256", "-18446744073709551616"}) {
        const auto v = BigInt::parse(text).value();
        auto bytes = v.to_bytes();
        assert(bytes.size() == v.byte_len());
        assert(BigInt::from_bytes(bytes.data(), bytes.size()).value() == v);
        const auto saved = bytes;
        assert(!v.write_bytes(bytes.data(), bytes.size()-1) && bytes == saved);
    }
    assert(!BigInt::from_bytes(nullptr, 1));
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
