// native.cpp - stdin timing driver for the Razryad Core benchmark protocol.
// Groups: a header line "op count repeats" followed by count lines "a b"
// (signed decimal). For each group the pairs are preparsed, warmed up once,
// then timed over repeats passes with steady_clock; every result goes
// through a compiler barrier. No IO or formatting happens inside the timed
// loop. Output per group: total elapsed integer ns, then one result line per
// pair (divrem and sqrtrem emit two fields), computed outside the timer.
// Ops: add sub mul square divrem gcd lcm pow (b preparsed as u32)
//      sqrtrem (nonnegative a) factorial (a preparsed as u32).
// Build: g++ -O3 -std=c++17 bench/native.cpp -o bench/native
#include "../cpp/razryad.hpp"

#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

namespace {

using razryad::BigInt;

enum class Op {
    Add, Sub, Mul, Square, DivRem, Gcd, Lcm, Pow, SqrtRem, Factorial
};

struct Pair {
    BigInt a;
    BigInt b;
    // Preparsed small operand: pow takes u32(b), factorial takes u32(a).
    std::uint32_t small = 0;
};

[[noreturn]] void fatal(const std::string& message)
{
    std::cerr << "native: " << message << '\n';
    std::exit(1);
}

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

Op parse_op(const std::string& token)
{
    if (token == "add") return Op::Add;
    if (token == "sub") return Op::Sub;
    if (token == "square") return Op::Square;
    if (token == "mul") return Op::Mul;
    if (token == "divrem") return Op::DivRem;
    if (token == "gcd") return Op::Gcd;
    if (token == "lcm") return Op::Lcm;
    if (token == "pow") return Op::Pow;
    if (token == "sqrtrem") return Op::SqrtRem;
    if (token == "factorial") return Op::Factorial;
    fatal("unknown op: " + token);
}

// Compiler barrier: the empty asm with a memory clobber forces the result
// object to be materialized so -O3 cannot eliminate the timed computation.
void keep_alive(const void* p)
{
    asm volatile("" : : "r"(p) : "memory");
}

std::uint32_t checked_small(const BigInt& v)
{
    if (v.sign() < 0) {
        fatal("negative argument");
    }
    const std::vector<std::uint32_t>& w = v.magnitude().words();
    if (w.empty()) {
        return 0;
    }
    if (w.size() > 1) {
        fatal("oversized argument");
    }
    return w[0];
}

// One pass over all pairs; the op is fixed for the whole group.
void run_pass(Op op, const std::vector<Pair>& pairs)
{
    for (const Pair& p : pairs) {
        switch (op) {
        case Op::Add: {
            const BigInt r = p.a.add(p.b);
            keep_alive(&r);
            break;
        }
        case Op::Sub: {
            const BigInt r = p.a.sub(p.b);
            keep_alive(&r);
            break;
        }
        case Op::Square: {
            const BigInt r = p.a.square();
            keep_alive(&r);
            break;
        }
        case Op::Mul: {
            const BigInt r = p.a.mul(p.b);
            keep_alive(&r);
            break;
        }
        case Op::DivRem: {
            const auto [q, r] = p.a.divrem(p.b);
            keep_alive(&q);
            keep_alive(&r);
            break;
        }
        case Op::Gcd: {
            const BigInt r = p.a.gcd(p.b);
            keep_alive(&r);
            break;
        }
        case Op::Lcm: {
            const BigInt r = p.a.lcm(p.b);
            keep_alive(&r);
            break;
        }
        case Op::Pow: {
            const BigInt r = p.a.pow(p.small);
            keep_alive(&r);
            break;
        }
        case Op::SqrtRem: {
            const auto [s, r] = p.a.sqrtrem();
            keep_alive(&s);
            keep_alive(&r);
            break;
        }
        case Op::Factorial: {
            const BigInt r = BigInt::factorial(p.small);
            keep_alive(&r);
            break;
        }
        }
    }
}

// Result formatting happens outside the timed region only.
std::string result_line(Op op, const Pair& p)
{
    switch (op) {
    case Op::Add: return p.a.add(p.b).to_string();
    case Op::Sub: return p.a.sub(p.b).to_string();
    case Op::Square: return p.a.square().to_string();
    case Op::Mul: return p.a.mul(p.b).to_string();
    case Op::DivRem: {
        const auto [q, r] = p.a.divrem(p.b);
        return q.to_string() + " " + r.to_string();
    }
    case Op::Gcd: return p.a.gcd(p.b).to_string();
    case Op::Lcm: return p.a.lcm(p.b).to_string();
    case Op::Pow: return p.a.pow(p.small).to_string();
    case Op::SqrtRem: {
        const auto [s, r] = p.a.sqrtrem();
        return s.to_string() + " " + r.to_string();
    }
    case Op::Factorial: return BigInt::factorial(p.small).to_string();
    }
    return "0"; // unreachable: the switch covers every op
}

} // namespace

int main()
{
    std::string line;
    while (true) {
        // Read the group header, skipping blank lines.
        bool have_header = false;
        while (std::getline(std::cin, line)) {
            if (line.find_first_not_of(" \t\r") != std::string::npos) {
                have_header = true;
                break;
            }
        }
        if (!have_header) {
            break; // end of input
        }
        const std::vector<std::string> header = split(line);
        if (header.size() != 3) {
            fatal("header must be 'op count repeats'");
        }
        const Op op = parse_op(header[0]);
        const unsigned long long count = std::stoull(header[1]);
        const unsigned long long repeats = std::stoull(header[2]);

        // Preparse every pair once; parsing never enters the timed region.
        std::vector<Pair> pairs;
        pairs.reserve(count);
        for (unsigned long long i = 0; i < count; ++i) {
            if (!std::getline(std::cin, line)) {
                fatal("truncated pair block");
            }
            const std::vector<std::string> t = split(line);
            if (t.size() != 2) {
                fatal("pair line must be 'a b'");
            }
            const auto a = BigInt::parse(t[0]);
            const auto b = BigInt::parse(t[1]);
            if (!a || !b) {
                fatal("pair operands must be signed decimals");
            }
            Pair p;
            p.a = *a;
            p.b = *b;
            if (op == Op::Pow) {
                p.small = checked_small(*b);
            } else if (op == Op::Factorial) {
                p.small = checked_small(*a);
            }
            pairs.push_back(std::move(p));
        }

        // Warm up once so first-touch costs stay out of the timed region.
        run_pass(op, pairs);

        // Timed region: repeats full passes over all pairs, nothing else.
        const auto start = std::chrono::steady_clock::now();
        for (unsigned long long rep = 0; rep < repeats; ++rep) {
            run_pass(op, pairs);
        }
        const auto stop = std::chrono::steady_clock::now();
        const long long elapsed_ns =
                std::chrono::duration_cast<std::chrono::nanoseconds>(
                        stop - start).count();

        std::cout << elapsed_ns << '\n';
        for (const Pair& p : pairs) {
            std::cout << result_line(op, p) << '\n';
        }
    }
    return 0;
}