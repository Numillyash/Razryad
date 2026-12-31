// bz_alloc.cpp - RZ-Q177: dynamic-allocation profile of the W64
// Burnikel-Ziegler signed divrem. Standalone C++17; needs only
// razryad.hpp and the standard library.
//
// Input:  whitespace-separated decimal pairs "a b" until EOF.
// Output: one line per pair: calls total_bytes peak_live_bytes q r
//   calls           - operator new invocations during signed divrem
//   total_bytes     - bytes requested by operator new during divrem
//   peak_live_bytes - peak still-live bytes above the pre-divrem
//                     baseline during divrem
//   q r             - Euclidean quotient and remainder (r >= 0), or
//                     division_by_zero when b == 0
// Parsing and formatting are excluded from the counters; allocations
// of the results themselves are included. A 16-byte header before
// every payload stores its size so unsized deletes can restore the
// live count; sized deletes read the same header as the single
// source of truth. Over-aligned allocations are not counted.
//
// Self-check per pair: after the results are destroyed the live-byte
// count must equal the pre-divrem baseline, and after the operands
// too, the pre-parse baseline. Any drift prints to stderr and exits
// with status 2.
#include "razryad.hpp"

#include <cstddef>
#include <cstdlib>
#include <iostream>
#include <new>
#include <string>
#include <utility>

namespace {

constexpr std::size_t kHdr = 16; // malloc block is 16-aligned; +16 keeps it

std::size_t g_live = 0;  // live requested bytes (always tracked)
std::size_t g_peak = 0;  // peak live above the window baseline
std::size_t g_total = 0; // bytes requested inside the current window
unsigned long long g_calls = 0;
std::size_t g_base = 0;  // live bytes when the current window opened
bool g_window = false;   // counters run only during signed divrem

inline void* alloc_raw(std::size_t n)
{
    if (n > SIZE_MAX - kHdr) return nullptr;
    void* base = std::malloc(n + kHdr);
    if (!base) return nullptr;
    ::new (base) std::size_t(n);
    return static_cast<char*>(base) + kHdr;
}

inline void free_raw(void* p)
{
    if (!p) return;
    char* base = static_cast<char*>(p) - kHdr;
    g_live -= *reinterpret_cast<std::size_t*>(base);
    std::free(base);
}

inline void count(std::size_t n)
{
    if (!g_window) return;
    ++g_calls;
    g_total += n;
    if (g_peak < g_live - g_base) g_peak = g_live - g_base;
}

struct Window {
    Window() { g_window = true; g_calls = 0; g_total = 0; g_peak = 0;
               g_base = g_live; }
    ~Window() { g_window = false; }
};

} // namespace

void* operator new(std::size_t n)
{
    void* p = alloc_raw(n);
    if (!p) throw std::bad_alloc();
    g_live += n;
    count(n);
    return p;
}

void* operator new[](std::size_t n)
{
    void* p = alloc_raw(n);
    if (!p) throw std::bad_alloc();
    g_live += n;
    count(n);
    return p;
}

void* operator new(std::size_t n, const std::nothrow_t&) noexcept
{
    void* p = alloc_raw(n);
    if (p) { g_live += n; count(n); }
    return p;
}

void* operator new[](std::size_t n, const std::nothrow_t&) noexcept
{
    void* p = alloc_raw(n);
    if (p) { g_live += n; count(n); }
    return p;
}

void operator delete(void* p) noexcept { free_raw(p); }
void operator delete[](void* p) noexcept { free_raw(p); }
void operator delete(void* p, std::size_t) noexcept { free_raw(p); }
void operator delete[](void* p, std::size_t) noexcept { free_raw(p); }

int main()
{
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string sa, sb;
    while (std::cin >> sa >> sb) {
        const std::size_t base0 = g_live;
        auto a = razryad::BigInt::parse(sa);
        auto b = razryad::BigInt::parse(sb);
        if (!a || !b) {
            std::cerr << "parse fail: " << sa << " " << sb << "\n";
            return 1;
        }
        const std::size_t base1 = g_live; // operands alive, divrem next

        razryad::BigInt q;
        razryad::BigUint r;
        bool ok = true;
        {
            Window w;
            try {
                auto pr = a->divrem(*b);
                q = std::move(pr.first);
                r = std::move(pr.second);
            } catch (const std::domain_error&) {
                ok = false;
            }
        }
        const unsigned long long calls = g_calls;
        const std::size_t total = g_total, peak = g_peak;

        // Formatting happens with the window closed: excluded.
        std::cout << calls << " " << total << " " << peak;
        if (ok) {
            std::cout << " " << q.to_string() << " " << r.to_string();
        } else {
            std::cout << " division_by_zero";
        }
        std::cout << "\n";

        q = razryad::BigInt();
        r = razryad::BigUint();
        if (g_live != base1) {
            std::cerr << "leak after result destruction: live=" << g_live
                      << " baseline=" << base1 << "\n";
            return 2;
        }
        a.reset();
        b.reset();
        if (g_live != base0) {
            std::cerr << "leak after operand destruction: live=" << g_live
                      << " baseline=" << base0 << "\n";
            return 2;
        }
    }
    return 0;
}