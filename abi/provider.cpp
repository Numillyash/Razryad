// provider.cpp - C ABI provider for the Razryad core (RZ-Q134).
// Implements every op of razryad.h on top of ../cpp/razryad.hpp. Rules:
// no exception crosses the boundary, results are staged in unique_ptrs
// and published only on success (output slots stay unchanged on
// failure), and there is no global state.
#define RAZRYAD_BUILD
#include "razryad.h"

#include "../cpp/razryad.hpp"

#include <memory>
#include <string>
#include <vector>

using razryad::BigInt;

// Opaque handle. Borrowed inputs are never modified or freed.
struct rz_int {
    BigInt value;
};

namespace {

// The header limits indices, shifts, degrees, exponents and factorial
// arguments to 0..10000.
constexpr std::uint64_t SMALL_MAX = 10000;

// Extracts a nonnegative small argument (<= 10000) from a handle.
bool small_arg(const rz_int* x, std::uint32_t& out)
{
    if (x == nullptr) {
        return false;
    }
    const BigInt& v = x->value;
    if (v.sign() < 0) {
        return false;
    }
    const auto& w = v.magnitude().words();
    if (w.size() > 1) {
        return false; // above 2^32 - 1, hence above the limit
    }
    const std::uint64_t val = w.empty() ? std::uint64_t(0) : w[0];
    if (val > SMALL_MAX) {
        return false;
    }
    out = static_cast<std::uint32_t>(val);
    return true;
}

// b must be NULL exactly for these unary ops (header contract).
bool unary_op(std::uint32_t op)
{
    return op == RZ_NEG || op == RZ_SQUARE || op == RZ_SQRTREM
            || op == RZ_NOT || op == RZ_FACTORIAL || op == RZ_FIB;
}

// second must be non-NULL exactly for these ops (header contract).
bool dual_out_op(std::uint32_t op)
{
    return op == RZ_DIVREM || op == RZ_SQRTREM || op == RZ_ROOTREM;
}

bool known_op(std::uint32_t op)
{
    return op >= RZ_ADD && op <= RZ_BINOM; // contiguous enum 1..21
}

std::unique_ptr<rz_int> handle(BigInt v)
{
    return std::make_unique<rz_int>(rz_int{std::move(v)});
}

} // namespace

extern "C" {

RZ_API uint32_t razryad_v1_version(void)
{
    return 1u;
}

RZ_API int32_t razryad_v1_parse(const char* text, size_t len, rz_int** out)
{
    if (out == nullptr || text == nullptr) {
        return RZ_INVALID;
    }
    std::unique_ptr<rz_int> staged;
    try {
        const std::string s(text, len);
        const std::optional<BigInt> v = BigInt::parse(s);
        if (!v) {
            return RZ_INVALID;
        }
        staged = handle(*v);
    } catch (...) {
        return RZ_INTERNAL;
    }
    *out = staged.release();
    return RZ_OK;
}

RZ_API int32_t razryad_v1_from_bytes(const uint8_t* data, size_t len, rz_int** out)
{
    if (!out || len > PTRDIFF_MAX) return RZ_INVALID;
    try {
        auto value = BigInt::from_bytes(data, len);
        if (!value) return RZ_INVALID;
        *out = handle(std::move(*value)).release();
        return RZ_OK;
    } catch (...) {
        return RZ_INTERNAL;
    }
}

RZ_API int32_t razryad_v1_to_bytes(const rz_int* x, uint8_t* buf, size_t cap, size_t* len)
{
    if (!x || !len || (!buf && cap)) return RZ_INVALID;
    *len = x->value.byte_len();
    if (buf && !x->value.write_bytes(buf, cap)) return RZ_BUFFER;
    return RZ_OK;
}

RZ_API int32_t razryad_v1_decode(uint32_t mode, const uint8_t* data, size_t len, rz_int** out)
{
    if (!data || !out || !len || len > PTRDIFF_MAX || mode > RZ_HEX) return RZ_INVALID;
    try {
        auto x = mode == RZ_HEX
            ? BigInt::from_hex(std::string(reinterpret_cast<const char*>(data), len))
            : BigInt::from_raw(data, len, BigInt::Encoding(mode));
        if (!x) return RZ_INVALID;
        *out = handle(std::move(*x)).release();
        return RZ_OK;
    } catch (...) { return RZ_INTERNAL; }
}

RZ_API int32_t razryad_v1_encode(const rz_int* x, uint32_t mode, size_t width,
                                uint8_t* buf, size_t cap, size_t* len)
{
    if (!x || !len || (!buf && cap) || mode > RZ_HEX || width > PTRDIFF_MAX ||
        (mode == RZ_HEX && width)) return RZ_INVALID;
    try {
        std::vector<uint8_t> bytes;
        if (mode == RZ_HEX) {
            auto s = x->value.to_hex();
            bytes.assign(s.begin(), s.end());
        } else {
            auto raw = x->value.to_raw(BigInt::Encoding(mode));
            if (!raw) return RZ_DOMAIN;
            bytes = std::move(*raw);
        }
        if (width && width < bytes.size()) return RZ_DOMAIN;
        *len = width ? width : bytes.size();
        if (!buf) return RZ_OK;
        if (cap < *len) return RZ_BUFFER;
        const size_t pad = *len - bytes.size();
        const bool little = mode & 1;
        std::fill_n(buf + (little ? bytes.size() : 0), pad, x->value.sign() < 0 ? 255 : 0);
        std::copy(bytes.begin(), bytes.end(), buf + (little ? 0 : pad));
        return RZ_OK;
    } catch (...) { return RZ_INTERNAL; }
}

RZ_API void razryad_v1_release(rz_int* x)
{
    delete x; // NULL allowed
}

RZ_API int32_t razryad_v1_format(const rz_int* x, char* buf,
        size_t capacity, size_t* len)
{
    if (x == nullptr || len == nullptr) {
        return RZ_INVALID;
    }
    if (buf == nullptr && capacity != 0) {
        return RZ_INVALID; // the length query requires capacity 0
    }
    std::string s;
    try {
        s = x->value.to_string();
    } catch (...) {
        return RZ_INTERNAL;
    }
    *len = s.size(); // decimal bytes exclude NUL
    if (buf == nullptr) {
        return RZ_OK; // length query
    }
    if (capacity < s.size()) {
        return RZ_BUFFER; // no partial write; required length in *len
    }
    for (size_t i = 0; i < s.size(); ++i) {
        buf[i] = s[i];
    }
    return RZ_OK;
}

RZ_API int32_t razryad_v1_apply(uint32_t op, const rz_int* a, const rz_int* b,
        rz_int** out, rz_int** second)
{
    if (!known_op(op) || a == nullptr || out == nullptr) {
        return RZ_INVALID;
    }
    const bool unary = unary_op(op);
    if (unary ? (b != nullptr) : (b == nullptr)) {
        return RZ_INVALID; // b NULL exactly for the unary ops
    }
    const bool dual = dual_out_op(op);
    if (dual) {
        if (second == nullptr || second == out) {
            return RZ_INVALID;
        }
    } else if (second != nullptr) {
        return RZ_INVALID;
    }

    std::unique_ptr<rz_int> r1, r2;
    try {
        switch (op) {
        case RZ_ADD:
            r1 = handle(a->value.add(b->value));
            break;
        case RZ_SUB:
            r1 = handle(a->value.sub(b->value));
            break;
        case RZ_MUL:
            r1 = handle(a->value.mul(b->value));
            break;
        case RZ_DIVREM: {
            if (b->value.is_zero()) {
                return RZ_DIV_ZERO;
            }
            auto [q, r] = a->value.divrem(b->value);
            r1 = handle(q);
            r2 = handle(BigInt::from_biguint(std::move(r)));
            break;
        }
        case RZ_GCD:
            r1 = handle(a->value.gcd(b->value));
            break;
        case RZ_LCM:
            r1 = handle(a->value.lcm(b->value));
            break;
        case RZ_CMP: {
            // The comparison result -1/0/1 is published as an integer
            // handle; the status stays RZ_OK.
            const int c = a->value.compare(b->value);
            BigInt v;
            if (c != 0) {
                v = *BigInt::parse(c < 0 ? "-1" : "1");
            }
            r1 = handle(v);
            break;
        }
        case RZ_NEG:
            r1 = handle(a->value.neg());
            break;
        case RZ_SQUARE:
            r1 = handle(a->value.square());
            break;
        case RZ_SQRTREM: {
            if (a->value.sign() < 0) {
                return RZ_DOMAIN;
            }
            auto [s, r] = a->value.sqrtrem();
            r1 = handle(s);
            r2 = handle(BigInt::from_biguint(std::move(r)));
            break;
        }
        case RZ_POW: {
            std::uint32_t e;
            if (!small_arg(b, e)) {
                return RZ_DOMAIN;
            }
            r1 = handle(a->value.pow(e));
            break;
        }
        case RZ_ROOTREM: {
            std::uint32_t degree;
            if (!small_arg(b, degree) || degree == 0) {
                return RZ_DOMAIN; // degree must be positive, <= 10000
            }
            auto [root, rem] = a->value.rootrem(degree);
            r1 = handle(root);
            r2 = handle(rem);
            break;
        }
        case RZ_AND:
            r1 = handle(a->value.bit_and(b->value));
            break;
        case RZ_OR:
            r1 = handle(a->value.bit_or(b->value));
            break;
        case RZ_XOR:
            r1 = handle(a->value.bit_xor(b->value));
            break;
        case RZ_NOT:
            r1 = handle(a->value.bit_not());
            break;
        case RZ_SHL: {
            std::uint32_t k;
            if (!small_arg(b, k)) {
                return RZ_DOMAIN;
            }
            r1 = handle(a->value.shl(k));
            break;
        }
        case RZ_SHR: {
            std::uint32_t k;
            if (!small_arg(b, k)) {
                return RZ_DOMAIN;
            }
            r1 = handle(a->value.shr(k));
            break;
        }
        case RZ_FACTORIAL: {
            std::uint32_t n;
            if (!small_arg(a, n)) {
                return RZ_DOMAIN;
            }
            r1 = handle(BigInt::factorial(n));
            break;
        }
        case RZ_FIB: {
            std::uint32_t n;
            if (!small_arg(a, n)) {
                return RZ_DOMAIN;
            }
            r1 = handle(BigInt::fibonacci(n));
            break;
        }
        case RZ_BINOM: {
            std::uint32_t n, k;
            if (!small_arg(a, n) || !small_arg(b, k)) {
                return RZ_DOMAIN;
            }
            // k > n yields zero by the core's convention.
            r1 = handle(BigInt::binomial(n, k));
            break;
        }
        default:
            return RZ_INVALID; // unreachable: known_op covers 1..21
        }
    } catch (const std::domain_error&) {
        return RZ_DOMAIN;
    } catch (...) {
        return RZ_INTERNAL;
    }

    // Publish only after every result stage succeeded.
    *out = r1.release();
    if (dual) {
        *second = r2.release();
    }
    return RZ_OK;
}

} // extern "C"