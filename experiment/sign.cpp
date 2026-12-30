// sign.cpp - controlled W32 sign-comparison experiment (RZ-Q127).
// Research only. Compares the razryad sign-magnitude BigInt (SM) against a
// minimal two's-complement (TC) signed integer over vector<uint32_t> with
// independent add/sub/neg/cmp. The TC canonical form follows
// core-v1.ru.md: zero is one zero word; a leading zero word is dropped only
// while the next word's sign bit is 0, a leading all-ones word only while
// the next word's sign bit is 1; addition sign-extends and reserves an
// extra word, then normalises.
//
// Build (run from experiment/):
//   g++ -O2 -std=c++17 sign.cpp -o sign
//   g++ -O2 -std=c++17 -fsanitize=undefined -fno-sanitize-recover=all sign.cpp -o sign_ubsan
#include "../cpp/razryad.hpp"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <vector>

namespace {

using razryad::BigInt;
using razryad::BigUint;

constexpr std::uint32_t MASK = 0xFFFFFFFFu;
constexpr std::uint32_t TOPBIT = 0x80000000u;

// ---------------------------------------------------------------------------
// Minimal two's-complement signed integer over W32 words.
// ---------------------------------------------------------------------------
struct Tc {
    std::vector<std::uint32_t> w;

    static void normalize(std::vector<std::uint32_t>& v)
    {
        while (v.size() > 1) {
            const std::uint32_t top = v.back();
            const bool below_sign = (v[v.size() - 2] & TOPBIT) != 0;
            if (top == 0 && !below_sign) {
                v.pop_back();
            } else if (top == MASK && below_sign) {
                v.pop_back();
            } else {
                break;
            }
        }
    }

    static Tc from_words(std::vector<std::uint32_t> v)
    {
        normalize(v);
        if (v.empty()) {
            v.push_back(0); // zero is one zero word
        }
        Tc t;
        t.w = std::move(v);
        return t;
    }

    bool is_zero() const { return w.size() == 1 && w[0] == 0; }

    // Sign bit of the most significant word (1 == negative).
    int sign() const { return (w.back() & TOPBIT) != 0 ? -1 : 1; }

    // Sign-extend to n words: the top word's sign bit fills the reserve.
    static std::uint32_t sign_fill(const Tc& v)
    {
        return (v.w.back() & TOPBIT) != 0 ? MASK : 0;
    }

    // Two's-complement addition: sign-extend both operands to the wider
    // length plus one reserved word, add through a u64 carry, then
    // normalise. The carry out of the top word is discarded; the
    // reserved word makes overflow impossible for sign-extended inputs.
    static Tc add(const Tc& a, const Tc& b)
    {
        const size_t m = std::max(a.w.size(), b.w.size()) + 1;
        const std::uint32_t fa = sign_fill(a);
        const std::uint32_t fb = sign_fill(b);
        std::vector<std::uint32_t> out(m, 0);
        std::uint64_t carry = 0;
        for (size_t i = 0; i < m; ++i) {
            const std::uint32_t xa = i < a.w.size() ? a.w[i] : fa;
            const std::uint32_t xb = i < b.w.size() ? b.w[i] : fb;
            const std::uint64_t s =
                    std::uint64_t(xa) + std::uint64_t(xb) + carry;
            out[i] = static_cast<std::uint32_t>(s);
            carry = s >> 32;
        }
        return from_words(std::move(out));
    }

    // Two's complement: sign-extend first (so the most negative value
    // does not overflow in place), then ~x + 1 through a u64 carry
    // chain, then normalise. core-v1.ru.md: negating -128 in W8 first
    // extends 80 FF and yields 80 00.
    static Tc neg(const Tc& a)
    {
        const size_t n = a.w.size() + 1;
        const std::uint32_t fill = sign_fill(a);
        std::vector<std::uint32_t> out(n, 0);
        std::uint64_t carry = 1;
        for (size_t i = 0; i < n; ++i) {
            const std::uint32_t x = i < a.w.size() ? a.w[i] : fill;
            // ~x stays 32-bit: the complement of a word is a word.
            const std::uint64_t s = std::uint64_t(~x) + carry;
            out[i] = static_cast<std::uint32_t>(s);
            carry = s >> 32;
        }
        return from_words(std::move(out));
    }

    static Tc sub(const Tc& a, const Tc& b) { return add(a, neg(b)); }

    // Three-way comparison: zeros first, then signs, then the
    // sign-extended word patterns top-down as unsigned. In two's
    // complement the pattern order is already the value order for both
    // signs (a larger pattern means a larger value), so no flip is
    // needed for negatives.
    static int cmp(const Tc& a, const Tc& b)
    {
        if (a.is_zero() && b.is_zero()) {
            return 0;
        }
        if (a.is_zero()) {
            return b.sign() < 0 ? 1 : -1;
        }
        if (b.is_zero()) {
            return a.sign() < 0 ? -1 : 1;
        }
        const int sa = a.sign();
        const int sb = b.sign();
        if (sa != sb) {
            return sa < sb ? -1 : 1;
        }
        const size_t n = std::max(a.w.size(), b.w.size());
        for (size_t k = 0; k < n; ++k) {
            const size_t i = n - 1 - k;
            const std::uint32_t x = i < a.w.size()
                    ? a.w[i]
                    : ((a.w.back() & TOPBIT) != 0 ? MASK : 0);
            const std::uint32_t y = i < b.w.size()
                    ? b.w[i]
                    : ((b.w.back() & TOPBIT) != 0 ? MASK : 0);
            if (x != y) {
                return x < y ? -1 : 1;
            }
        }
        return 0;
    }

    // Decimal text of the value. Conversion helper only (not part of the
    // compared operations); reuses the razryad word division.
    std::string to_decimal() const
    {
        if (is_zero()) {
            return "0";
        }
        const bool negative = sign() < 0;
        const Tc mag = negative ? neg(*this) : *this;
        std::vector<std::uint32_t> v = mag.w;
        razryad::words::trim(v);
        const BigUint base = BigUint::from_words(
                std::vector<std::uint32_t>{1000000000u});
        BigUint rest = BigUint::from_words(std::move(v));
        std::string out;
        while (!rest.is_zero()) {
            std::vector<std::uint32_t> q, r;
            razryad::words::divmod_words(rest.words(), base.words(), q, r);
            std::string part =
                    std::to_string(r.empty() ? std::uint32_t(0) : r[0]);
            if (!q.empty()) {
                // Not the most significant chunk: pad to nine digits.
                while (part.size() < 9) {
                    part.insert(part.begin(), '0');
                }
            }
            out = part + out;
            rest = BigUint::from_words(std::move(q));
        }
        return negative ? "-" + out : out;
    }
};

// Convert a razryad BigInt into the TC representation (setup only).
// Positive: magnitude words, plus a reserved zero word when the top
// sign bit is set (128 -> 80 00). Negative: zero-extend the magnitude
// by one word when its top sign bit is set, negate in place (~x + 1),
// then normalise; the extra word absorbs overflow.
Tc from_bigint(const BigInt& v)
{
    std::vector<std::uint32_t> w = v.magnitude().words();
    razryad::words::trim(w);
    if (w.empty()) {
        return Tc::from_words(std::vector<std::uint32_t>{0});
    }
    if (v.sign() < 0) {
        if ((w.back() & TOPBIT) != 0) {
            // Magnitude does not fit a negative len-word field: extend
            // by one zero word first; the extra word absorbs the
            // most-negative case without overflow.
            w.push_back(0);
        }
        std::uint64_t carry = 1;
        for (size_t i = 0; i < w.size(); ++i) {
            const std::uint64_t s = std::uint64_t(~w[i]) + carry;
            w[i] = static_cast<std::uint32_t>(s);
            carry = s >> 32;
        }
    } else if ((w.back() & TOPBIT) != 0) {
        // Positive with the top sign bit set: reserve a zero word so
        // the value stays positive (core-v1.ru.md: 128 -> 80 00).
        w.push_back(0);
    }
    return Tc::from_words(std::move(w));
}

// ---------------------------------------------------------------------------
// Barriers and checksums: results are consumed, never discarded.
// ---------------------------------------------------------------------------
void consume(const void* p)
{
    asm volatile("" :: "g"(p) : "memory");
}

// ---------------------------------------------------------------------------
// Default protocol: stdin lines "all a b" -> exactly
// "a b cmp neg_a sum diff", computed with the TC implementation and
// converted back to decimal.
// ---------------------------------------------------------------------------
std::vector<std::string> split(const std::string& line)
{
    std::vector<std::string> out;
    size_t i = 0;
    while (i < line.size()) {
        while (i < line.size()
                && (line[i] == ' ' || line[i] == '\t' || line[i] == '\r')) {
            ++i;
        }
        const size_t start = i;
        while (i < line.size()
                && line[i] != ' ' && line[i] != '\t' && line[i] != '\r') {
            ++i;
        }
        if (i > start) {
            out.push_back(line.substr(start, i - start));
        }
    }
    return out;
}

int run_default()
{
    std::string line;
    while (std::getline(std::cin, line)) {
        const std::vector<std::string> t = split(line);
        if (t.size() != 3 || t[0] != "all") {
            std::cout << "invalid\n";
            continue;
        }
        const auto a = BigInt::parse(t[1]);
        const auto b = BigInt::parse(t[2]);
        if (!a || !b) {
            std::cout << "invalid\n";
            continue;
        }
        const Tc ta = from_bigint(*a);
        const Tc tb = from_bigint(*b);
        const Tc sum = Tc::add(ta, tb);
        const Tc diff = Tc::sub(ta, tb);
        const Tc nega = Tc::neg(ta);
        std::cout << ta.to_decimal() << ' ' << tb.to_decimal() << ' '
                  << Tc::cmp(ta, tb) << ' ' << nega.to_decimal() << ' '
                  << sum.to_decimal() << ' ' << diff.to_decimal() << '\n';
    }
    return 0;
}

// ---------------------------------------------------------------------------
// Bench protocol (RZ-Q127a): prebuilt balanced random-sign pairs at
// 32/256/1024/2048 bits (seed 126), 256 pairs per width, true random
// u32 words with the top bit set (exact bit width). Each row is one raw
// paired sample: 4 widths x 4 ops x 2 impls x 11 samples = 352 rows,
// no medians, the implementation that runs first alternates per sample.
// Each sample is 64 sweeps over the bucket. No parsing, formatting or
// conversion happens inside the timed regions; results are consumed
// through a compiler barrier and only the lowest word feeds the
// checksum (no vector copies, no full-word hashing). Outputs are
// compared between implementations before any timing. The average
// actual input payload (stored vector size * 4 bytes) is measured
// separately per representation; sizeof is reported separately; no
// peak-memory claims are made.
// ---------------------------------------------------------------------------
constexpr int kSamples = 11;
constexpr int kSweeps = 64;
constexpr int kPairsPerWidth = 256;
struct Pair {
    BigInt a_sm, b_sm;
    Tc a_tc, b_tc;
};

std::vector<Pair> make_pairs()
{
    std::mt19937_64 rng(126);
    std::vector<Pair> out;
    const int sizes[] = {32, 256, 1024, 2048};
    for (int bits : sizes) {
        const size_t nwords = size_t(bits) / 32;
        for (int i = 0; i < kPairsPerWidth; ++i) {
            // Balanced sign combinations: (+,+), (+,-), (-,+), (-,-).
            const bool neg_a = (i % 4) >= 2;
            const bool neg_b = (i % 2) != 0;
            auto make_value = [&](bool negative) {
                // True random u32 words with the top bit set: exactly
                // `bits` significant bits, no decimal round-trip.
                std::vector<std::uint32_t> w(nwords);
                for (std::uint32_t& x : w) {
                    x = static_cast<std::uint32_t>(rng());
                }
                w.back() |= TOPBIT;
                BigInt v = BigInt::from_biguint(
                        BigUint::from_words(std::move(w)));
                return negative ? v.neg() : v;
            };
            Pair p;
            p.a_sm = make_value(neg_a);
            p.b_sm = make_value(neg_b);
            p.a_tc = from_bigint(p.a_sm);
            p.b_tc = from_bigint(p.b_sm);
            out.push_back(std::move(p));
        }
    }
    return out;
}

// Cross-check both implementations on every pair before timing.
bool cross_check(const std::vector<Pair>& pairs)
{
    for (const Pair& p : pairs) {
        if (Tc::cmp(p.a_tc, p.b_tc) != p.a_sm.compare(p.b_sm)) {
            return false;
        }
        if (Tc::neg(p.a_tc).to_decimal() != p.a_sm.neg().to_string()) {
            return false;
        }
        if (Tc::add(p.a_tc, p.b_tc).to_decimal()
                != p.a_sm.add(p.b_sm).to_string()) {
            return false;
        }
        if (Tc::sub(p.a_tc, p.b_tc).to_decimal()
                != p.a_sm.sub(p.b_sm).to_string()) {
            return false;
        }
    }
    return true;
}

// One timed sample for one implementation and kind: `sweeps` passes
// over the bucket; ns_per_op is per operation. kind: 0=cmp(a,b),
// 1=neg(a), 2=add(a,b), 3=sub(a,b). The result is consumed through a
// compiler barrier; only its lowest word feeds the checksum (no
// copies, no full-word hashing).
struct OpSample {
    double ns;
    std::uint64_t checksum;
};

OpSample run_op(const std::vector<Pair>& pairs, int from, int count,
        int sweeps, bool tc_impl, int kind)
{
    std::uint64_t cksm = 0;
    const auto start = std::chrono::steady_clock::now();
    for (int sw = 0; sw < sweeps; ++sw) {
        for (int i = 0; i < count; ++i) {
            const Pair& p = pairs[from + i];
            if (kind == 0) {
                const int c = tc_impl
                        ? Tc::cmp(p.a_tc, p.b_tc)
                        : p.a_sm.compare(p.b_sm);
                cksm += static_cast<std::uint64_t>(c) + 1; // keep -1 visible
                consume(&c);
            } else if (kind == 1) {
                if (tc_impl) {
                    const Tc r = Tc::neg(p.a_tc);
                    cksm += r.w[0];
                    consume(&r);
                } else {
                    const BigInt r = p.a_sm.neg();
                    const std::vector<std::uint32_t>& mw =
                            r.magnitude().words();
                    cksm += mw.empty() ? 0u : mw[0];
                    consume(&r);
                }
            } else if (kind == 2) {
                if (tc_impl) {
                    const Tc r = Tc::add(p.a_tc, p.b_tc);
                    cksm += r.w[0];
                    consume(&r);
                } else {
                    const BigInt r = p.a_sm.add(p.b_sm);
                    const std::vector<std::uint32_t>& mw =
                            r.magnitude().words();
                    cksm += mw.empty() ? 0u : mw[0];
                    consume(&r);
                }
            } else {
                if (tc_impl) {
                    const Tc r = Tc::sub(p.a_tc, p.b_tc);
                    cksm += r.w[0];
                    consume(&r);
                } else {
                    const BigInt r = p.a_sm.sub(p.b_sm);
                    const std::vector<std::uint32_t>& mw =
                            r.magnitude().words();
                    cksm += mw.empty() ? 0u : mw[0];
                    consume(&r);
                }
            }
        }
    }
    const auto end = std::chrono::steady_clock::now();
    consume(&cksm);
    OpSample s;
    s.ns = double(std::chrono::duration_cast<std::chrono::nanoseconds>(
            end - start).count()) / (double(sweeps) * count);
    s.checksum = cksm;
    return s;
}

int run_bench()
{
    const std::vector<Pair> pairs = make_pairs();
    if (!cross_check(pairs)) {
        std::cerr << "sign: SM/TC cross-check failed\n";
        return 1;
    }
    const int per_size = static_cast<int>(pairs.size()) / 4;
    const int sizes[] = {32, 256, 1024, 2048};
    const char* opnames[] = {"cmp", "neg", "add", "sub"};

    std::cout
            << "size_bits,impl,op,sample,ns_per_op,checksum,payload_bytes,"
               "sizeof_type\n";
    for (int si = 0; si < 4; ++si) {
        const int bits = sizes[si];
        const int from = si * per_size;
        for (int kind = 0; kind < 4; ++kind) {
            // Actual average input payload: stored vector size * 4
            // bytes over the bucket, measured separately per
            // representation. neg consumes one operand, the rest two.
            double sm_payload = 0, tc_payload = 0;
            for (int i = 0; i < per_size; ++i) {
                const Pair& p = pairs[from + i];
                const size_t sm_w = p.a_sm.magnitude().words().size()
                        + (kind == 1
                                    ? 0
                                    : p.b_sm.magnitude().words().size());
                const size_t tc_w = p.a_tc.w.size()
                        + (kind == 1 ? 0 : p.b_tc.w.size());
                sm_payload += double(sm_w) * 4;
                tc_payload += double(tc_w) * 4;
            }
            sm_payload /= per_size;
            tc_payload /= per_size;
            for (int s = 0; s < kSamples; ++s) {
                // The implementation that runs first alternates per
                // sample; each run emits one raw row (no medians).
                const bool sm_first = (s % 2) == 0;
                auto run_one = [&](bool tc_impl, const char* impl_name,
                        double payload, size_t type_size) {
                    const OpSample r = run_op(pairs, from, per_size,
                            kSweeps, tc_impl, kind);
                    std::ostringstream ns_s;
                    ns_s << std::setprecision(17) << r.ns;
                    std::ostringstream pay_s;
                    pay_s << std::fixed << std::setprecision(2) << payload;
                    std::cout << bits << ',' << impl_name << ','
                              << opnames[kind] << ',' << s << ','
                              << ns_s.str() << ',' << r.checksum << ','
                              << pay_s.str() << ',' << type_size << '\n';
                };
                if (sm_first) {
                    run_one(false, "sm", sm_payload, sizeof(BigInt));
                    run_one(true, "tc", tc_payload, sizeof(Tc));
                } else {
                    run_one(true, "tc", tc_payload, sizeof(Tc));
                    run_one(false, "sm", sm_payload, sizeof(BigInt));
                }
            }
        }
    }
    return 0;
}

} // namespace

int main(int argc, char** argv)
{
    if (argc > 1 && std::string(argv[1]) == "--bench") {
        return run_bench();
    }
    return run_default();
}
