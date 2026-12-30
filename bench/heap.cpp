// Single-thread probe for ordinary vector allocations, never linked into the library.
#include "razryad.hpp"
#include <cstddef>
#include <cstdlib>
#include <iostream>
#include <new>

namespace {
struct alignas(std::max_align_t) Header { std::size_t size; };
std::size_t live, peak, calls;
}

void* operator new(std::size_t n) {
    if (n > SIZE_MAX - sizeof(Header)) throw std::bad_alloc();
    auto raw = std::malloc(sizeof(Header) + n);
    if (!raw) throw std::bad_alloc();
    auto h = new(raw) Header{n};
    live += n;
    peak = std::max(peak, live);
    ++calls;
    return h + 1;
}

void operator delete(void* ptr) noexcept {
    if (!ptr) return;
    auto h = static_cast<Header*>(ptr) - 1;
    live -= h->size;
    std::free(h);
}
void operator delete(void* ptr, std::size_t) noexcept { ::operator delete(ptr); }

int main() {
    std::string op, x, y;
    while (std::cin >> op >> x >> y) {
        const auto a = razryad::BigInt::parse(x).value();
        const auto b = razryad::BigInt::parse(y).value();
        if (op != "gcd" && op != "lcm") return 2;
        const auto base = live;
        calls = 0;
        peak = base;
        const auto result = op == "gcd" ? a.gcd(b) : a.lcm(b);
        const auto count = calls, extra = peak - base;
        std::cout << count << ' ' << extra << ' ' << result.to_string() << '\n';
    }
}
