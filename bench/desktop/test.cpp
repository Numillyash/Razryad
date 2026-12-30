#include "../../cpp/karatsuba.hpp"
#include <cassert>

using namespace razryad;
int main() {
    for (size_t n=1; n<=512; ++n) {
        auto a=BigUint::from_words(std::vector<uint32_t>(n,UINT32_MAX));
        std::vector<uint32_t> words(n,0);
        words.back()=1;
        auto b=BigUint::from_words(std::move(words));
        const auto expected=a.mul(b);
        assert(desktop::mul32(a,b,16)==expected);
        if (n%2==0) assert(desktop::mul64(a,b,24)==expected);
        else {
            try { desktop::mul64(a,b,24); assert(false); }
            catch(const std::invalid_argument&) {}
        }
    }
    const auto one=BigUint::from_words({1});
    const auto huge=BigUint::from_words(std::vector<uint32_t>(514,1));
    for(auto product:{desktop::mul32,desktop::mul64}) {
        for(auto pair:{std::make_pair(one,huge),std::make_pair(huge,huge),
                       std::make_pair(BigUint{},BigUint{})}) {
            try { product(pair.first,pair.second,16); assert(false); }
            catch(const std::invalid_argument&) {}
        }
        try { product(one,one,0); assert(false); }
        catch(const std::invalid_argument&) {}
    }
}
