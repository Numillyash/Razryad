#pragma once
#include <chrono>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

// Protocol for the positive, decimal benchmark inputs in compare.py.
// Materialize the same results for the timed pass and the verification pass.
enum class Op { Add, Sub, Mul, DivRem, Gcd, Lcm, Pow };

template<class Number, class Parse, class Compute, class Format>
void benchmark(Parse parse, Compute compute, Format format) {
    struct Pair { Number a, b; unsigned exponent; };
    std::string name;
    size_t count, repeats;
    while (std::cin >> name >> count >> repeats) {
        const std::string names[] = {"add","sub","mul","divrem","gcd","lcm","pow"};
        size_t index = 0;
        while (index < std::size(names) && name != names[index]) ++index;
        if (index == std::size(names)) throw std::invalid_argument(name);
        const auto op = static_cast<Op>(index);
        std::vector<Pair> pairs;
        pairs.reserve(count);
        for (size_t i = 0; i < count; ++i) {
            std::string a, b;
            if (!(std::cin >> a >> b)) throw std::invalid_argument("missing pair");
            pairs.push_back({parse(a), parse(b), op == Op::Pow ? unsigned(std::stoul(b)) : 0u});
        }
        auto pass = [&](auto emit) {
            for (const auto& p : pairs) {
                Number result;
                if (op == Op::DivRem) {
                    Number rem;
                    compute(op, p.a, p.b, p.exponent, result, &rem);
                    emit(result, &rem);
                } else {
                    compute(op, p.a, p.b, p.exponent, result, nullptr);
                    emit(result, nullptr);
                }
            }
        };
        auto consume = [](const Number& value, const Number* rem) {
            asm volatile("" : : "r"(&value), "r"(rem) : "memory");
        };
        pass(consume);
        const auto start = std::chrono::steady_clock::now();
        for (size_t i = 0; i < repeats; ++i) pass(consume);
        const auto dt = std::chrono::steady_clock::now() - start;
        std::cout << std::chrono::duration_cast<std::chrono::nanoseconds>(dt).count() << '\n';
        pass([&](const Number& value, const Number* rem) {
            std::cout << format(value);
            if (rem) std::cout << ' ' << format(*rem);
            std::cout << '\n';
        });
    }
}
