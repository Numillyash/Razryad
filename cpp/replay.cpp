// replay.cpp - stdin driver for the Razryad Core benchmark protocol.
// Lines: "op a [b]". Output: one line with decimal result(s) separated by
// spaces, or division_by_zero / domain / invalid. Build:
//   g++ -O2 -std=c++17 replay.cpp -o replay
#include "razryad.hpp"

#include <iostream>
#include <string>
#include <vector>

namespace {

using razryad::BigInt;
using razryad::BigUint;

constexpr unsigned long FACTORIAL_MAX = 10000;
constexpr unsigned long POW_MAX = 10000;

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

void emit(const std::string& line) { std::cout << line << '\n'; }
void emit_invalid() { emit("invalid"); }

// Factorial argument must be a nonnegative integer <= FACTORIAL_MAX;
// unparseable tokens are "invalid", out-of-range are "domain".
bool factorial_arg(const std::string& token, unsigned long& n)
{
    const std::optional<BigInt> v = BigInt::parse(token);
    if (!v) {
        return false;
    }
    const BigUint bound = BigUint::from_words(
            std::vector<std::uint32_t>{static_cast<std::uint32_t>(
                    FACTORIAL_MAX)});
    if (v->sign() < 0 || v->magnitude().compare(bound) > 0) {
        return false;
    }
    const std::vector<std::uint32_t>& w = v->magnitude().words();
    n = w.empty() ? 0 : w[0];
    return true;
}

// Exponent argument must be a nonnegative integer <= POW_MAX;
// unparseable tokens are "invalid", out-of-range are "domain".
bool exponent_arg(const std::string& token, unsigned long& e)
{
    const std::optional<BigInt> v = BigInt::parse(token);
    if (!v) {
        return false;
    }
    const BigUint bound = BigUint::from_words(
            std::vector<std::uint32_t>{static_cast<std::uint32_t>(
                    POW_MAX)});
    if (v->sign() < 0 || v->magnitude().compare(bound) > 0) {
        return false;
    }
    const std::vector<std::uint32_t>& w = v->magnitude().words();
    e = w.empty() ? 0 : w[0];
    return true;
}

} // namespace

int main()
{
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.find_first_not_of(" \t\r") == std::string::npos) {
            continue; // skip blank lines
        }
        const std::vector<std::string> t = split(line);
        const std::string& op = t[0];

        if (op == "not" || op == "fib") {
            if (t.size() != 2) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]);
            if (!a) { emit_invalid(); continue; }
            unsigned long n;
            if (op == "not") emit(a->bit_not().to_string());
            else if (factorial_arg(t[1], n)) emit(BigInt::fibonacci(n).to_string());
            else emit("domain");
        } else if (op == "and" || op == "or" || op == "xor" || op == "shl" ||
                   op == "shr" || op == "rootrem" || op == "binom") {
            if (t.size() != 3) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]), b = BigInt::parse(t[2]);
            if (!a || !b) { emit_invalid(); continue; }
            unsigned long n, k;
            if (op == "and") emit(a->bit_and(*b).to_string());
            else if (op == "or") emit(a->bit_or(*b).to_string());
            else if (op == "xor") emit(a->bit_xor(*b).to_string());
            else if (!exponent_arg(t[2], k)) emit("domain");
            else if (op == "shl") emit(a->shl(k).to_string());
            else if (op == "shr") emit(a->shr(k).to_string());
            else if (op == "binom") {
                if (factorial_arg(t[1], n)) emit(BigInt::binomial(n,k).to_string());
                else emit("domain");
            } else if (!k || (a->sign() < 0 && k % 2 == 0)) emit("domain");
            else {
                const auto [r, rem] = a->rootrem(k);
                emit(r.to_string() + " " + rem.to_string());
            }
        } else if (op == "add" || op == "sub" || op == "mul") {
            if (t.size() != 3) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]);
            const auto b = BigInt::parse(t[2]);
            if (!a || !b) { emit_invalid(); continue; }
            if (op == "add") { emit(a->add(*b).to_string()); }
            else if (op == "sub") { emit(a->sub(*b).to_string()); }
            else { emit(a->mul(*b).to_string()); }
        } else if (op == "cmp") {
            if (t.size() != 3) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]);
            const auto b = BigInt::parse(t[2]);
            if (!a || !b) { emit_invalid(); continue; }
            emit(std::to_string(a->compare(*b)));
        } else if (op == "divrem") {
            if (t.size() != 3) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]);
            const auto b = BigInt::parse(t[2]);
            if (!a || !b) { emit_invalid(); continue; }
            if (b->is_zero()) { emit("division_by_zero"); continue; }
            const auto [q, r] = a->divrem(*b);
            emit(q.to_string() + " " + r.to_string());
        } else if (op == "sqrtrem") {
            if (t.size() != 2) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]);
            if (!a) { emit_invalid(); continue; }
            if (a->sign() < 0) { emit("domain"); continue; }
            const auto [s, r] = a->sqrtrem();
            emit(s.to_string() + " " + r.to_string());
        } else if (op == "factorial") {
            if (t.size() != 2) { emit_invalid(); continue; }
            unsigned long n = 0;
            if (!factorial_arg(t[1], n)) {
                // Distinguish garbage (invalid) from out-of-range (domain).
                emit(BigInt::parse(t[1]) ? "domain" : "invalid");
                continue;
            }
            emit(BigInt::factorial(static_cast<unsigned>(n)).to_string());
        } else if (op == "pow") {
            if (t.size() != 3) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]);
            if (!a) { emit_invalid(); continue; }
            unsigned long e = 0;
            if (!exponent_arg(t[2], e)) {
                // Distinguish garbage (invalid) from out-of-range.
                emit(BigInt::parse(t[2]) ? "domain" : "invalid");
                continue;
            }
            emit(a->pow(static_cast<std::uint32_t>(e)).to_string());
        } else if (op == "gcd" || op == "lcm") {
            if (t.size() != 3) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]);
            const auto b = BigInt::parse(t[2]);
            if (!a || !b) { emit_invalid(); continue; }
            emit(op == "gcd" ? a->gcd(*b).to_string()
                             : a->lcm(*b).to_string());
        } else if (op == "neg" || op == "square") {
            if (t.size() != 2) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]);
            if (!a) { emit_invalid(); continue; }
            emit((op == "neg" ? a->neg() : a->square()).to_string());
        } else if (op == "parse") {
            if (t.size() != 2) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]);
            if (!a) { emit_invalid(); continue; }
            emit(a->to_string());
        } else if (op == "all") {
            if (t.size() != 3) { emit_invalid(); continue; }
            const auto a = BigInt::parse(t[1]);
            const auto b = BigInt::parse(t[2]);
            if (!a || !b) { emit_invalid(); continue; }
            std::string out = a->to_string() + " " + b->to_string();
            out += " " + std::to_string(a->compare(*b));
            out += " " + a->neg().to_string();
            out += " " + a->add(*b).to_string();
            out += " " + a->sub(*b).to_string();
            out += " " + a->mul(*b).to_string();
            if (b->is_zero()) {
                out += " division_by_zero";
            } else {
                const auto [q, r] = a->divrem(*b);
                out += " " + q.to_string() + " " + r.to_string();
            }
            emit(out);
        } else {
            emit_invalid();
        }
    }
    return 0;
}
