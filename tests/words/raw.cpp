// raw.cpp - RZ-Q148: standalone native-word test driver for the final W64
// kernels (razryad.hpp, commit 3ddcfc1). Binary protocol over stdin/stdout;
// no decimal parsing anywhere in the hot path. raw.py supplies the cases
// and the independent Python-int oracle.
//
// Record (input, all little-endian):
//   u8 op | u32 na | u32 nb | na * u64 A words | nb * u64 B words
// Ops:
//   0 mul       BigUint::mul(A, B)                  -> 1 value
//   1 square    BigUint::square(A)                  -> 1 value
//   2 divrem    BigUint::divrem(A, B)               -> q, r
//   3 sqrtrem   BigUint::sqrtrem(A)                 -> s, r
//   4 gcd       BigInt::gcd (hybrid dispatcher)     -> 1 value
//   5 gcd_bin   BigInt::gcd_binary (Stein)          -> 1 value
//   6 gcd_leh   BigInt::gcd_lehmer (batched)        -> 1 value
// Result (output):
//   u8 op | u32 nq | u32 nr | nq u64 | nr u64
// A single result carries up to two values: divrem/sqrtrem split it as
// (q, r); the scalar ops always set nr = 0.
//
// Usage: raw raw [hw|portable|ubsan|hw-nosub]   (tag echoed on stderr)
// stdout is flushed after every result so the Python side can interleave
// reads and writes without deadlock.

#include "razryad.hpp"
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

using razryad::BigInt;
using razryad::BigUint;

namespace {

std::vector<std::uint64_t> g_words;

[[noreturn]] void die(const char* msg) {
    std::fprintf(stderr, "raw: %s\n", msg);
    std::exit(1);
}

template <class T>
T read_le(std::FILE* f) {
    unsigned char buf[sizeof(T)];
    if (std::fread(buf, 1, sizeof(T), f) != sizeof(T)) {
        die("short read");
    }
    T v = 0;
    for (size_t i = 0; i < sizeof(T); ++i) v |= T(buf[i]) << (8 * i);
    return v;
}

template <class T>
void write_le(std::FILE* f, T v) {
    unsigned char buf[sizeof(T)];
    for (size_t i = 0; i < sizeof(T); ++i) buf[i] = (v >> (8 * i)) & 0xFF;
    std::fwrite(buf, 1, sizeof(T), f);
}

const std::vector<std::uint64_t>& read_operand(std::FILE* f, std::uint32_t n) {
    g_words.resize(n);
    for (std::uint32_t i = 0; i < n; ++i) g_words[i] = read_le<std::uint64_t>(f);
    return g_words;
}

BigUint operand(std::FILE* f, std::uint32_t n) {
    return BigUint::from_words(read_operand(f, n));
}

void emit(std::uint8_t op, const std::vector<std::uint64_t>& q,
          const std::vector<std::uint64_t>& r) {
    write_le<std::uint8_t>(stdout, op);
    write_le<std::uint32_t>(stdout, static_cast<std::uint32_t>(q.size()));
    write_le<std::uint32_t>(stdout, static_cast<std::uint32_t>(r.size()));
    for (std::uint64_t w : q) write_le<std::uint64_t>(stdout, w);
    for (std::uint64_t w : r) write_le<std::uint64_t>(stdout, w);
    std::fflush(stdout);
}

void emit_scalar(std::uint8_t op, const BigUint& v) {
    emit(op, v.words(), {});
}

void emit_pair(std::uint8_t op, const BigUint& q, const BigUint& r) {
    emit(op, q.words(), r.words());
}

}  // namespace

int main(int argc, char** argv) {
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);
    _setmode(_fileno(stdout),_O_BINARY);
#endif
    if (argc > 1) {
        std::fprintf(stderr, "raw: build tag %s\n", argv[1]);
    }
#if defined(RAZRYAD_PORTABLE)
    std::fprintf(stderr, "raw: RAZRYAD_PORTABLE build\n");
#elif defined(RZ_NO_SUBMUL)
    std::fprintf(stderr, "raw: RZ_NO_SUBMUL build\n");
#endif
    for (;;) {
        unsigned char opb;
        if (std::fread(&opb, 1, 1, stdin) != 1) break;  // clean EOF
        const std::uint8_t op = opb;
        const std::uint32_t na = read_le<std::uint32_t>(stdin);
        const std::uint32_t nb = read_le<std::uint32_t>(stdin);
        if (na > 4096 || nb > 4096) die("operand too large");
        switch (op) {
            case 0: {  // mul
                const BigUint a = operand(stdin, na);
                const BigUint b = operand(stdin, nb);
                emit_scalar(op, a.mul(b));
                break;
            }
            case 1: {  // square
                const BigUint a = operand(stdin, na);
                emit_scalar(op, a.square());
                break;
            }
            case 2: {  // divrem
                const BigUint a = operand(stdin, na);
                const BigUint b = operand(stdin, nb);
                if (b.is_zero()) die("divrem by zero");
                auto [q, r] = BigUint::divrem(a, b);
                emit_pair(op, q, r);
                break;
            }
            case 3: {  // sqrtrem
                const BigUint a = operand(stdin, na);
                auto [s, r] = a.sqrtrem();
                emit_pair(op, s, r);
                break;
            }
            case 4:  // gcd hybrid
            case 5:  // gcd binary
            case 6: {  // gcd lehmer
                const BigUint a = operand(stdin, na);
                const BigUint b = operand(stdin, nb);
                const BigInt x = BigInt::from_biguint(a);
                const BigInt y = BigInt::from_biguint(b);
                const BigUint g = op == 4 ? x.gcd(y).magnitude()
                                : op == 5 ? x.gcd_binary(y).magnitude()
                                          : x.gcd_lehmer(y).magnitude();
                emit_scalar(op, g);
                break;
            }
            default:
                die("unknown op");
        }
    }
    return 0;
}
