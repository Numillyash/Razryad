#include "razryad.hpp"
#include <chrono>
#include <iostream>
using I = razryad::BigInt;

int main(int, char** argv) {
    auto y = I::parse(argv[1]).value();
    int count = std::stoi(argv[2]);
    for (int j=0; j<12; ++j) {
        auto x = y;
        auto start = std::chrono::steady_clock::now();
        for (int i=0; i<count; ++i) x = x.add(y);
        auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::steady_clock::now()-start).count();
        std::cout << ns << " " << x.to_string() << "\n";
    }
}
