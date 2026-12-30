#include <openssl/bn.h>
#include <memory>
#include "external.hpp"

struct Bn {
    std::unique_ptr<BIGNUM, decltype(&BN_free)> value{BN_new(), BN_free};
    Bn() { if (!value) throw std::bad_alloc(); }
    BIGNUM* get() const { return value.get(); }
};

Bn parse(const std::string& s) {
    Bn value;
    auto raw = value.get();
    if (BN_dec2bn(&raw, s.c_str()) != int(s.size())) throw std::invalid_argument(s);
    return value;
}

std::string format(const Bn& value) {
    auto release = [](char* p) { OPENSSL_free(p); };
    std::unique_ptr<char, decltype(release)> text(BN_bn2dec(value.get()), release);
    if (!text) throw std::bad_alloc();
    return text.get();
}

int main() {
    std::unique_ptr<BN_CTX, decltype(&BN_CTX_free)> context(BN_CTX_new(), BN_CTX_free);
    if (!context) throw std::bad_alloc();
    auto compute = [ctx = context.get()](Op op, const Bn& a, const Bn& b,
                                         unsigned, Bn& result, Bn* rem) {
        auto x = a.get(), y = b.get(), r = result.get();
        int ok = 0;
        switch (op) {
        case Op::Add: ok = BN_add(r, x, y); break;
        case Op::Sub: ok = BN_sub(r, x, y); break;
        case Op::Mul: ok = BN_mul(r, x, y, ctx); break;
        case Op::DivRem: ok = BN_div(r, rem->get(), x, y, ctx); break;
        case Op::Gcd: ok = BN_gcd(r, x, y, ctx); break;
        case Op::Lcm: {
            Bn g, q;
            ok = BN_gcd(g.get(), x, y, ctx) &&
                 BN_div(q.get(), nullptr, x, g.get(), ctx) &&
                 BN_mul(r, q.get(), y, ctx);
            break;
        }
        case Op::Pow: ok = BN_exp(r, x, y, ctx); break;
        }
        if (!ok) throw std::runtime_error("BIGNUM operation failed");
    };
    benchmark<Bn>(parse, compute, format);
}
