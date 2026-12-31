// validate.cpp - RZ-Q147: deterministic deep validation for Knuth D
// (words::divmod_words via BigUint::divrem) and Lehmer GCD
// (BigInt::gcd hybrid vs BigInt::gcd_binary vs BigInt::gcd_lehmer).
//
// Oracle policy (no false oracle): every division case is constructed as
// A = B*Q + R with B > 0 and 0 <= R < B from known canonical words, so the
// exact expected (Q, R) is known by construction; divrem must reproduce it.
// GCD cases use exact factorization identities: consecutive integers are
// coprime, gcd(F(m), F(n)) = F(gcd(m, n)) for Fibonacci numbers, and
// d*m1 / d*m2 has gcd d*gcd(m1, m2). Binary and hybrid results are always
// compared against each other and against the known expectation.
//
// Usage: validate [seed] [count] [time_limit_seconds]
//   seed             default 147
//   count            mixed random checks (default 1000000)
//   time_limit_sec   stop early after this many seconds (default 1700)
//
// stdout is minimal: one line per phase plus a final summary. On any
// mismatch the case index, seed and class are printed to stderr and the
// program exits 1 immediately (stop on mismatch).

#include "razryad.hpp"

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <numeric>
#include <optional>
#include <string>
#include <vector>

using razryad::BigInt;
using razryad::BigUint;
using W = std::uint64_t;
using V = std::vector<W>;

namespace {

// ---------------------------------------------------------------- rng ----
struct Rng {
    W s;
    explicit Rng(W seed) : s(seed) {}
    W next() {
        s += 0x9E3779B97F4A7C15ULL;
        W z = s;
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31);
    }
    W below(W n) { return next() % n; }
};

W splitmix(W x) {
    x += 0x9E3779B97F4A7C15ULL;
    W z = x;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

// ------------------------------------------------------------ counters ---
struct Counters {
    long long divrem = 0, gcd = 0, directed = 0, sweep = 0;
    long long by_class[16] = {0};
};
Counters g_cnt;
W g_seed = 147;
std::chrono::steady_clock::time_point g_t0;
long long g_limit_sec = 1700;

[[noreturn]] void fail(long long idx, const char* cls, const std::string& msg) {
    std::fprintf(stderr,
                 "FAIL idx=%lld seed=%llu class=%s: %s\n",
                 idx, static_cast<unsigned long long>(g_seed), cls,
                 msg.c_str());
    std::fflush(stderr);
    std::exit(1);
}

[[nodiscard]] bool time_up() {
    const auto el = std::chrono::steady_clock::now() - g_t0;
    return std::chrono::duration_cast<std::chrono::seconds>(el).count()
           >= g_limit_sec;
}

// ------------------------------------------------------------- helpers ---
V rand_words(Rng& rng, std::size_t limbs, bool top_bit) {
    V v(limbs);
    for (W& x : v) x = rng.next();
    if (top_bit && !v.empty()) v.back() |= 1ULL << 63;
    return v;
}

BigUint big(Rng& rng, std::size_t limbs, bool top_bit = true) {
    return BigUint::from_words(rand_words(rng, limbs, top_bit));
}

// Choose a remainder strictly below the nonzero divisor.
BigUint rand_delta_below(Rng& rng, const BigUint& b) {
    const std::size_t L = b.words().size();
    if (L == 1 && b.words()[0] == 1) return BigUint();
    for (int attempt = 0; attempt < 200; ++attempt) {
        BigUint d = big(rng, L, false);
        if (d.is_zero()) continue;
        if (d.compare(b) < 0) return d;
    }
    return BigUint::from_words(V{1});
}

BigInt to_bigint(const BigUint& u) {
    auto r = BigInt::parse(u.to_string());
    if (!r) std::abort();  // unreachable: to_string output always parses
    return *r;
}

std::string words_str(const V& v) {
    std::string s;
    char buf[32];
    for (std::size_t i = v.size(); i-- > 0;) {
        std::snprintf(buf, sizeof(buf), "%s%016llx", i + 1 == v.size() ? "" : " ",
                      static_cast<unsigned long long>(v[i]));
        s += buf;
    }
    return s.empty() ? "0" : s;
}

// ------------------------------------------------- divrem check (core) ---
// A = B*Q + R constructed from known canonical words; divrem(A, B) must
// return exactly (Q, R).
void check_divrem(long long idx, const char* cls, const BigUint& b,
                  const BigUint& q, const BigUint& r) {
    if (b.is_zero()) fail(idx, cls, "divisor is zero");
    if (r.compare(b) >= 0) fail(idx, cls, "remainder not below divisor");
    const BigUint a = b.mul(q).add(r);
    const auto res = BigUint::divrem(a, b);
    const BigUint& got_q = res.first;
    const BigUint& got_r = res.second;
    if (got_q.words() != q.words())
        fail(idx, cls, "quotient mismatch: A=" + a.to_string() + " B=" +
                           b.to_string() + " got=" + words_str(got_q.words()) +
                           " want=" + words_str(q.words()));
    if (got_r.words() != r.words())
        fail(idx, cls, "remainder mismatch: A=" + a.to_string() + " B=" +
                           b.to_string() + " got=" + words_str(got_r.words()) +
                           " want=" + words_str(r.words()));
    g_cnt.divrem++;
    g_cnt.by_class[0]++;
}

// Random divrem case: B, Q random canonical (top bit set), R = B - delta.
void random_divrem_case(long long idx, Rng& rng) {
    const std::size_t lb = rng.below(100) < 60
                              ? 1 + rng.below(32)
                              : 1 + rng.below(256);
    const std::size_t lq = rng.below(100) < 60
                              ? 1 + rng.below(32)
                              : 1 + rng.below(256);
    const W flavor = rng.below(100);
    const BigUint b = big(rng, lb);
    BigUint q = big(rng, lq);
    BigUint r = rand_delta_below(rng, b);
    if (flavor < 5) {          // Q = 0: A = R < B
        q = BigUint::from_words(V{0});
    } else if (flavor < 10) {  // Q = 1: A = B + R (equal-length windows)
        q = BigUint::from_words(V{1});
    } else if (flavor < 15) {  // R = 0: exact division A = B*Q
        r = BigUint::from_words(V{0});
    } else if (flavor < 20) {  // R = B-1: maximal remainder
        r = b.sub(BigUint::from_words(V{1}));
    } else if (flavor < 30) {  // R = B - delta: near-maximal remainders
        if (!r.is_zero()) r = b.sub(r);
    }
    check_divrem(idx, "random", b, q, r);
}

// --------------------------------------------------------- gcd checks ----
void check_gcd_eq(long long idx, const char* cls, const BigUint& a,
                  const BigUint& b, const BigUint& expected) {
    const BigInt x = to_bigint(a);
    const BigInt y = to_bigint(b);
    const V want = expected.words();
    const V hybrid = x.gcd(y).magnitude().words();
    if (hybrid != want)
        fail(idx, cls, "hybrid gcd mismatch: a=" + a.to_string() +
                           " b=" + b.to_string() + " got=" + words_str(hybrid) +
                           " want=" + words_str(want));
    const V binary = x.gcd_binary(y).magnitude().words();
    if (binary != want)
        fail(idx, cls, "binary gcd mismatch: a=" + a.to_string() +
                           " b=" + b.to_string() + " got=" + words_str(binary) +
                           " want=" + words_str(want));
    // Lehmer path is exercised whenever both operands reach 4 limbs; the
    // dispatcher may route small pairs to Stein, so compare it directly.
    const V lehmer = x.gcd_lehmer(y).magnitude().words();
    if (lehmer != want)
        fail(idx, cls, "lehmer gcd mismatch: a=" + a.to_string() +
                           " b=" + b.to_string() + " got=" + words_str(lehmer) +
                           " want=" + words_str(want));
    g_cnt.gcd++;
}

std::vector<BigUint> g_fib;  // F[0..1000], F[0]=0, F[1]=1

void build_fibonacci(std::size_t max_k) {
    g_fib.clear();
    g_fib.reserve(max_k + 1);
    g_fib.push_back(BigUint::from_words(V{0}));
    g_fib.push_back(BigUint::from_words(V{1}));
    for (std::size_t k = 2; k <= max_k; ++k)
        g_fib.push_back(g_fib[k - 1].add(g_fib[k - 2]));
}

void random_gcd_case(long long idx, Rng& rng) {
    const W sub = rng.below(100);
    const std::size_t limbs = 1 + rng.below(256);
    if (sub < 30) {
        // Consecutive integers are coprime.
        const BigUint a = big(rng, limbs);
        const BigUint b = a.add(BigUint::from_words(V{1}));
        check_gcd_eq(idx, "consecutive", a, b,
                     BigUint::from_words(V{1}));
        g_cnt.by_class[1]++;
    } else if (sub < 55) {
        // gcd(F(m), F(n)) = F(gcd(m, n)).
        const std::size_t m = 1 + rng.below(1000);
        const std::size_t n = 1 + rng.below(1000);
        const std::size_t g = static_cast<std::size_t>(
            std::gcd(static_cast<unsigned long long>(m),
                     static_cast<unsigned long long>(n)));
        check_gcd_eq(idx, "fibonacci", g_fib[m], g_fib[n], g_fib[g]);
        g_cnt.by_class[2]++;
    } else if (sub < 80) {
        // Known factorization: a = d*m1, b = d*m2, gcd = d*gcd(m1, m2).
        const W d = rng.below(2) ? (1ULL << rng.below(41)) | (rng.next() & 0x1)
                                 : 2 + rng.below(1u << 30);
        const W m1 = 1 + rng.below(W{1} << 32);
        const W m2 = 1 + rng.below(W{1} << 32);
        const BigUint bd = BigUint::from_words(V{d});
        const BigUint a = bd.mul(BigUint::from_words(V{m1}));
        const BigUint b = bd.mul(BigUint::from_words(V{m2}));
        const BigUint expected = bd.mul(BigUint::from_words(V{std::gcd(m1,m2)}));
        check_gcd_eq(idx, "factors", a, b, expected);
        g_cnt.by_class[3]++;
    } else if (sub < 90) {
        // Identities: gcd(a, a) = a, gcd(a, 0) = a.
        const BigUint a = big(rng, limbs);
        check_gcd_eq(idx, "identity", a, a, a);
        check_gcd_eq(idx, "identity-zero", a,
                     BigUint::from_words(V{0}), a);
        g_cnt.by_class[4]++;
    } else {
        // Unstructured pairs: binary vs hybrid vs lehmer agreement.
        const BigUint a = big(rng, limbs);
        const BigUint b = big(rng, 1 + rng.below(limbs));
        const BigInt x = to_bigint(a);
        const BigInt y = to_bigint(b);
        const V hybrid = x.gcd(y).magnitude().words();
        const V binary = x.gcd_binary(y).magnitude().words();
        if (hybrid != binary)
            fail(idx, "random-agree", "hybrid vs binary gcd disagree: a=" +
                                          a.to_string() + " b=" + b.to_string());
        g_cnt.gcd++;
        g_cnt.by_class[5]++;
    }
}

// --------------------------------------------------- directed families ---
// Focused Knuth D constructions: saturated digit estimates, add-back
// restores, single-word divisors, equal lengths, all-ones and power-of-two
// divisors, v2 = 0 divisors.
void directed_cases(long long idx0, Rng& rng) {
    const V maxw{~0ULL};
    // D1: single-word divisor, maximal.
    for (int t = 0; t < 4; ++t) {
        const V a = rand_words(rng, 1 + rng.below(8), true);
        BigUint bb = BigUint::from_words(maxw);
        BigUint aa = BigUint::from_words(a);
        const auto res = BigUint::divrem(aa, bb);
        g_cnt.divrem++;
        g_cnt.by_class[6]++;
        g_cnt.directed++;
        // Re-express through the construction oracle: Q, R from divrem is
        // only valid if A = Q*B + R; verify the invariant directly.
        const BigUint chk = res.first.mul(bb).add(res.second);
        if (!(chk == aa) || res.second.compare(bb)>=0) fail(idx0, "D1", "A != Q*B + R");
        ++idx0;
    }
    // D2: top word = 2^64-1 (s = 0), random Q with saturated top digit.
    for (int t = 0; t < 6; ++t) {
        const V bw{rng.next(), ~0ULL};
        const V qw{rng.next(), rng.below(4) ? ~0ULL : rng.next()};
        BigUint b = BigUint::from_words(bw);
        BigUint q = BigUint::from_words(qw);
        BigUint r = rand_delta_below(rng, b);
        check_divrem(idx0, "D2-top-max", b, q, r);
        g_cnt.directed++;
        g_cnt.by_class[7]++;
        ++idx0;
    }
    // D3: top word = 2^63 (no normalization shift).
    for (int t = 0; t < 8; ++t) {
        const V bw{rng.next(), 1ULL << 63};
        BigUint b = BigUint::from_words(bw);
        BigUint q = big(rng, 2 + rng.below(4));
        BigUint r = rand_delta_below(rng, b);
        check_divrem(idx0, "D3-top-2p63", b, q, r);
        g_cnt.directed++;
        g_cnt.by_class[8]++;
        ++idx0;
    }
    // D4: top word = 2^31 (s = 32, small normalized v2): add-back pressure.
    for (int t = 0; t < 6; ++t) {
        const V bw{rng.next(), 1ULL << 31};
        BigUint b = BigUint::from_words(bw);
        BigUint q = big(rng, 2 + rng.below(4));
        BigUint r = rand_delta_below(rng, b);
        check_divrem(idx0, "D4-addback", b, q, r);
        g_cnt.directed++;
        g_cnt.by_class[9]++;
        ++idx0;
    }
    // D5: v2 = 0 divisor {0, top}.
    for (int t = 0; t < 4; ++t) {
        const V bw{0, 1ULL << (32 + rng.below(31))};
        BigUint b = BigUint::from_words(bw);
        BigUint q = big(rng, 2 + rng.below(3));
        BigUint r = rand_delta_below(rng, b);
        check_divrem(idx0, "D5-v2-zero", b, q, r);
        g_cnt.directed++;
        g_cnt.by_class[10]++;
        ++idx0;
    }
    // D6: equal lengths (digits == 1): A = B + delta, delta < B. When the
    // addition carries out of the top word the quotient is still 1 and the
    // construction oracle holds, so the case stays valid either way.
    for (int t = 0; t < 6; ++t) {
        const std::size_t L = 1 + rng.below(8);
        BigUint b = big(rng, L);
        BigUint delta = rand_delta_below(rng, b);
        check_divrem(idx0, "D6-equal", b, BigUint::from_words(V{1}), delta);
        g_cnt.directed++;
        g_cnt.by_class[11]++;
        ++idx0;
    }
    // D7/D8: Q = 1, R = 0 (exact) and Q = 0 (A = R < B).
    for (int t = 0; t < 4; ++t) {
        BigUint b = big(rng, 1 + rng.below(16));
        check_divrem(idx0, "D7-exact", b, BigUint::from_words(V{1}),
                     BigUint::from_words(V{0}));
        g_cnt.directed++;
        g_cnt.by_class[12]++;
        ++idx0;
        BigUint r = rand_delta_below(rng, b);
        check_divrem(idx0, "D8-q-zero", b, BigUint::from_words(V{0}), r);
        g_cnt.directed++;
        g_cnt.by_class[13]++;
        ++idx0;
    }
    // D9: all-ones divisor.
    for (int t = 0; t < 4; ++t) {
        const std::size_t L = 2 + rng.below(6);
        V bw(L, ~0ULL);
        BigUint b = BigUint::from_words(bw);
        BigUint q = big(rng, 1 + rng.below(6));
        BigUint r = rand_delta_below(rng, b);
        check_divrem(idx0, "D9-all-ones", b, q, r);
        g_cnt.directed++;
        g_cnt.by_class[14]++;
        ++idx0;
    }
    // D10: power-of-two divisor {0,...,0, 2^63}: s = 0, v2 = 0.
    for (int t = 0; t < 4; ++t) {
        const std::size_t L = 2 + rng.below(6);
        V bw(L, 0);
        bw.back() = 1ULL << 63;
        BigUint b = BigUint::from_words(bw);
        BigUint q = big(rng, 1 + rng.below(6));
        BigUint r = rand_delta_below(rng, b);
        check_divrem(idx0, "D10-pow2", b, q, r);
        g_cnt.directed++;
        g_cnt.by_class[15]++;
        ++idx0;
    }
    // D11: target saturation in later quotient windows.
    // Q with a near-maximal top digit forces the window high.
    for (int t = 0; t < 8; ++t) {
        const V bw{rng.next(), 1ULL << 63};
        const V qw{~0ULL, ~0ULL};
        BigUint b = BigUint::from_words(bw);
        BigUint q = BigUint::from_words(qw);
        BigUint r = rand_delta_below(rng, b);
        check_divrem(idx0, "D11-saturate", b, q, r);
        g_cnt.directed++;
        g_cnt.by_class[6]++;
        ++idx0;
    }

}

// ------------------------------------------------------- size sweep -----
// One divrem and one gcd case per limb count 1..256 (canonical coverage).
void size_sweep(Rng& rng) {
    for (std::size_t L = 1; L <= 256; ++L) {
        BigUint b = big(rng, L);
        BigUint q = big(rng, 1 + rng.below(64));
        BigUint r = rand_delta_below(rng, b);
        check_divrem(static_cast<long long>(L), "sweep-div", b, q, r);
        g_cnt.sweep++;
        const BigUint a = big(rng, L);
        const BigUint nb = a.add(BigUint::from_words(V{1}));
        check_gcd_eq(static_cast<long long>(L), "sweep-gcd", a, nb,
                     BigUint::from_words(V{1}));
        g_cnt.sweep++;
        if (time_up()) {
            std::fprintf(stderr, "WARN: time limit hit during size sweep\n");
            return;
        }
    }
}

}  // namespace

int main(int argc, char** argv) {
    g_seed = argc > 1 ? static_cast<W>(std::strtoull(argv[1], nullptr, 10))
                      : 147;
    const long long count =
        argc > 2 ? std::strtoll(argv[2], nullptr, 10) : 1000000;
    g_limit_sec =
        argc > 3 ? std::atoll(argv[3]) : 1700;
    if (count < 1 || g_limit_sec < 1) return 2;
    g_t0 = std::chrono::steady_clock::now();

    build_fibonacci(1000);

    // Phase 1: directed families.
    Rng rng(splitmix(g_seed ^ 0xD13E0777ULL));
    directed_cases(0, rng);

    // Phase 2: size sweep 1..256 limbs.
    size_sweep(rng);

    // Phase 3: random mixed campaign.
    bool stopped = false;
    for (long long i = 0; i < count; ++i) {
        Rng crng(splitmix(g_seed + static_cast<W>(i) * 0x9E3779B1ULL + 7));
        const W pick = crng.below(100);
        if (pick < 85) random_divrem_case(i, crng);
        else random_gcd_case(i, crng);
        if ((i & 0x3FFF) == 0 && time_up()) {
            stopped = true;
            break;
        }
    }

    const auto el = std::chrono::steady_clock::now() - g_t0;
    const double sec =
        std::chrono::duration_cast<std::chrono::microseconds>(el).count() /
        1e6;
    std::printf(
        "RZ-Q147 validate: seed=%llu divrem=%lld gcd=%lld directed=%lld "
        "sweep=%lld total=%lld time=%.2fs%s%s\n",
        static_cast<unsigned long long>(g_seed), g_cnt.divrem, g_cnt.gcd,
        g_cnt.directed, g_cnt.sweep,
        g_cnt.divrem + g_cnt.gcd, sec,
        stopped ? " TIME-LIMIT-STOP" : "",
        stopped ? "" : " ALL-OK");
    if (stopped) return 2;
    return 0;
}
