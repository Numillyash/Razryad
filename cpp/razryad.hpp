// razryad.hpp - Razryad Core v1: standalone BigUint/BigInt, sign-magnitude.
// C++17, standard library only. The word layer is a direct translation of
// words.rs (base 2^32, least-significant word first). No RSA, no FFT.
#pragma once

#include <algorithm>
#include <cstdint>
#include <optional>
#include <numeric>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace razryad {

// ---------------------------------------------------------------------------
// Word layer: translation of words.rs. Vectors are base-2^32 magnitudes,
// least-significant word first; canonical form has no leading zero word and
// the empty vector denotes zero.
// ---------------------------------------------------------------------------
namespace words {

inline void trim(std::vector<std::uint32_t>& v)
{
    while (!v.empty() && v.back() == 0) {
        v.pop_back();
    }
}

inline int cmp(const std::vector<std::uint32_t>& a,
        const std::vector<std::uint32_t>& b)
{
    if (a.size() != b.size()) {
        return a.size() < b.size() ? -1 : 1;
    }
    for (size_t i = a.size(); i-- > 0;) {
        if (a[i] != b[i]) {
            return a[i] < b[i] ? -1 : 1;
        }
    }
    return 0;
}

inline std::vector<std::uint32_t> add(
        const std::vector<std::uint32_t>& a,
        const std::vector<std::uint32_t>& b)
{
    const size_t n = std::max(a.size(), b.size());
    std::vector<std::uint32_t> out;
    out.reserve(n + 1);
    std::uint64_t carry = 0;
    for (size_t i = 0; i < n; ++i) {
        carry += (i < a.size() ? std::uint64_t(a[i]) : std::uint64_t(0))
               + (i < b.size() ? std::uint64_t(b[i]) : std::uint64_t(0));
        out.push_back(static_cast<std::uint32_t>(carry));
        carry >>= 32;
    }
    if (carry != 0) {
        out.push_back(static_cast<std::uint32_t>(carry));
    }
    return out;
}

// Requires a >= b.
inline std::vector<std::uint32_t> sub(
        const std::vector<std::uint32_t>& a,
        const std::vector<std::uint32_t>& b)
{
    std::vector<std::uint32_t> out;
    out.reserve(a.size());
    std::uint64_t borrow = 0;
    for (size_t i = 0; i < a.size(); ++i) {
        const std::uint64_t y = (i < b.size() ? std::uint64_t(b[i])
                                              : std::uint64_t(0))
                + borrow;
        out.push_back(static_cast<std::uint32_t>(
                std::uint64_t(a[i]) - y));
        borrow = std::uint64_t(a[i]) < y ? std::uint64_t(1)
                                         : std::uint64_t(0);
    }
    trim(out);
    return out;
}

namespace detail {

inline unsigned leading_zeros(std::uint32_t x)
{
    unsigned n = 0;
    while (x != 0 && (x & 0x80000000u) == 0) {
        x <<= 1;
        ++n;
    }
    return n;
}

inline std::vector<std::uint32_t> shifted(
        const std::vector<std::uint32_t>& a, unsigned s)
{
    std::vector<std::uint32_t> v;
    v.reserve(a.size() + 1);
    std::uint64_t carry = 0;
    for (std::uint32_t x : a) {
        const std::uint64_t z = (std::uint64_t(x) << s) | carry;
        v.push_back(static_cast<std::uint32_t>(z));
        carry = z >> 32;
    }
    v.push_back(static_cast<std::uint32_t>(carry));
    return v;
}

} // namespace detail

// Divisor b must be nonzero with a nonzero top word. Single-word long
// division or normalized Knuth D. Fills q and r with r < b; when a < b the
// result is q = 0, r = a.
inline void divmod_words(const std::vector<std::uint32_t>& a,
        const std::vector<std::uint32_t>& b,
        std::vector<std::uint32_t>& q,
        std::vector<std::uint32_t>& r)
{
    if (cmp(a, b) < 0) {
        q.clear();
        r = a;
        return;
    }
    const size_t n = b.size();
    const size_t digits = a.size() - n + 1;
    q.assign(digits, std::uint32_t(0));
    if (n == 1) {
        const std::uint64_t d = b[0];
        std::uint64_t rem = 0;
        for (size_t i = a.size(); i-- > 0;) {
            const std::uint64_t z = (rem << 32) | a[i];
            q[i] = static_cast<std::uint32_t>(z / d);
            rem = z % d;
        }
        trim(q);
        r.assign(1, static_cast<std::uint32_t>(rem));
        trim(r);
        return;
    }
    constexpr std::uint64_t B = std::uint64_t(1) << 32;
    const unsigned s = detail::leading_zeros(b[n - 1]);
    std::vector<std::uint32_t> u = detail::shifted(a, s);
    const std::vector<std::uint32_t> v = detail::shifted(b, s);
    const std::uint64_t top = v[n - 1];
    for (size_t j = digits; j-- > 0;) {
        const std::uint64_t z =
                (std::uint64_t(u[j + n]) << 32) | std::uint64_t(u[j + n - 1]);
        std::uint64_t digit = std::min(z / top, B - 1);
        std::uint64_t rem = z - digit * top;
        // Test the next divisor word only while the RHS fits in u64.
        while (rem < B
                && digit * std::uint64_t(v[n - 2])
                        > (rem << 32) + std::uint64_t(u[j + n - 2])) {
            --digit;
            rem += top;
        }
        std::uint64_t borrow = 0;
        for (size_t i = 0; i < n; ++i) {
            const std::uint64_t product =
                    digit * std::uint64_t(v[i]) + borrow;
            const std::uint32_t prod32 = static_cast<std::uint32_t>(product);
            const bool under = std::uint64_t(u[j + i]) < std::uint64_t(prod32);
            u[j + i] = static_cast<std::uint32_t>(
                    std::uint64_t(u[j + i]) - std::uint64_t(prod32));
            borrow = (product >> 32) + (under ? std::uint64_t(1)
                                              : std::uint64_t(0));
        }
        const bool under = std::uint64_t(u[j + n]) < borrow;
        u[j + n] = static_cast<std::uint32_t>(
                std::uint64_t(u[j + n]) - borrow);
        if (under) {
            // The estimate can still be one too large. Restore one divisor.
            --digit;
            std::uint64_t carry = 0;
            for (size_t i = 0; i < n; ++i) {
                carry += std::uint64_t(u[j + i]) + std::uint64_t(v[i]);
                u[j + i] = static_cast<std::uint32_t>(carry);
                carry >>= 32;
            }
            u[j + n] = static_cast<std::uint32_t>(
                    std::uint64_t(u[j + n]) + carry);
        }
        q[j] = static_cast<std::uint32_t>(digit);
    }
    for (size_t i = 0; i < n; ++i) {
        const std::uint64_t pair =
                (std::uint64_t(u[i + 1]) << 32) | std::uint64_t(u[i]);
        u[i] = static_cast<std::uint32_t>(pair >> s);
    }
    u.resize(n);
    trim(q);
    trim(u);
    r = std::move(u);
}

} // namespace words

// ---------------------------------------------------------------------------
// BigUint: unsigned magnitude. Canonical sign-magnitude storage: a private
// word vector with no leading zero words; the empty vector denotes zero.
// ---------------------------------------------------------------------------
class BigUint {
public:
    BigUint() = default;

    static BigUint from_words(std::vector<std::uint32_t> w)
    {
        words::trim(w);
        BigUint out;
        out.words_ = std::move(w);
        return out;
    }

    // Digits only (no sign, no spaces); leading zeros normalize away.
    // Garbage yields an empty optional.
    static std::optional<BigUint> parse(const std::string& s)
    {
        if (s.empty()) {
            return std::nullopt;
        }
        for (char c : s) {
            if (c < '0' || c > '9') {
                return std::nullopt;
            }
        }
        const BigUint base = from_words(
                std::vector<std::uint32_t>{1000000000u});
        BigUint out;
        const size_t n = s.size();
        // Right-aligned chunks of nine digits; the first chunk is short
        // unless n is a multiple of nine.
        const size_t first = (n % 9 == 0) ? 9 : n % 9;
        for (size_t i = 0, take = first; i < n; i += take, take = 9) {
            std::uint64_t chunk = 0;
            for (size_t k = 0; k < take; ++k) {
                chunk = chunk * 10 + std::uint64_t(s[i + k] - '0');
            }
            out = out.mul(base).add(from_words(
                    std::vector<std::uint32_t>{
                            static_cast<std::uint32_t>(chunk)}));
        }
        return out;
    }

    std::string to_string() const
    {
        if (words_.empty()) {
            return "0";
        }
        const BigUint base = from_words(
                std::vector<std::uint32_t>{1000000000u});
        BigUint rest(*this);
        std::string out;
        while (!rest.words_.empty()) {
            std::vector<std::uint32_t> q, r;
            words::divmod_words(rest.words_, base.words_, q, r);
            // r < 10^9 fits in a single word here.
            std::string part = std::to_string(
                    r.empty() ? std::uint32_t(0) : r[0]);
            if (!q.empty()) {
                // Not the most significant chunk: pad to nine digits.
                while (part.size() < 9) {
                    part.insert(part.begin(), '0');
                }
            }
            out = part + out;
            rest = from_words(std::move(q));
        }
        return out;
    }

    int compare(const BigUint& other) const
    {
        return words::cmp(words_, other.words_);
    }

    bool is_zero() const { return words_.empty(); }

    BigUint add(const BigUint& other) const
    {
        return from_words(words::add(words_, other.words_));
    }

    // Requires compare(other) >= 0.
    BigUint sub(const BigUint& other) const
    {
        if (compare(other) < 0) {
            throw std::domain_error("BigUint subtraction underflow");
        }
        return from_words(words::sub(words_, other.words_));
    }

    // Schoolbook product, one output buffer and a 64-bit carry.
    BigUint mul(const BigUint& other) const
    {
        if (words_.empty() || other.words_.empty()) {
            return BigUint();
        }
        // Multiplication is commutative: iterate the shorter operand
        // outside so the outer loop stays short.
        const std::vector<std::uint32_t>& outer =
                other.words_.size() < words_.size() ? other.words_ : words_;
        const std::vector<std::uint32_t>& inner =
                other.words_.size() < words_.size() ? words_ : other.words_;
        std::vector<std::uint32_t> out(outer.size() + inner.size(), 0);
        for (size_t i = 0; i < outer.size(); ++i) {
            const std::uint64_t x = outer[i];
            std::uint64_t carry = 0;
            for (size_t j = 0; j < inner.size(); ++j) {
                const std::uint64_t cur = std::uint64_t(out[i + j])
                        + x * std::uint64_t(inner[j]) + carry;
                out[i + j] = static_cast<std::uint32_t>(cur);
                carry = cur >> 32;
            }
            // The previous row ends one word earlier.
            out[i + inner.size()] = static_cast<std::uint32_t>(carry);
        }
        return from_words(std::move(out));
    }

    // Accumulate i < j once, then double and add the diagonal in one pass.
    BigUint square() const
    {
        const size_t n = words_.size();
        std::vector<std::uint32_t> out(2*n, 0);
        for (size_t i = 0; i + 1 < n; ++i) {
            std::uint64_t carry = 0;
            const std::uint64_t x = words_[i];
            for (size_t j = i + 1; j < n; ++j) {
                const auto t = x * words_[j] + out[i+j] + carry;
                out[i+j] = static_cast<std::uint32_t>(t);
                carry = t >> 32;
            }
            out[i+n] = static_cast<std::uint32_t>(carry);
        }
        std::uint64_t carry = 0;
        for (size_t i = 0; i < n; ++i) {
            const auto d = std::uint64_t(words_[i]) * words_[i];
            const auto lo = 2ULL * out[2*i] + std::uint32_t(d) + carry;
            const auto hi = 2ULL * out[2*i+1] + (d >> 32) + (lo >> 32);
            out[2*i] = static_cast<std::uint32_t>(lo);
            out[2*i+1] = static_cast<std::uint32_t>(hi);
            carry = hi >> 32;
        }
        return from_words(std::move(out));
    }

    // Divisor must be nonzero.
    static std::pair<BigUint, BigUint> divrem(const BigUint& a,
            const BigUint& b)
    {
        if (b.words_.empty()) {
            throw std::domain_error("BigUint division by zero");
        }
        std::vector<std::uint32_t> q, r;
        words::divmod_words(a.words_, b.words_, q, r);
        return {from_words(std::move(q)), from_words(std::move(r))};
    }

    // Integer square root with remainder: n == s*s + r, 0 <= r <= 2*s.
    std::pair<BigUint, BigUint> sqrtrem() const
    {
        if (words_.empty()) {
            return {BigUint(), BigUint()};
        }
        // n = top * 2^(2k) + low. (isqrt(top)+1) * 2^k is an upper
        // bound even if top is a perfect square and low is nonzero.
        const size_t len = words_.size();
        const size_t k = len > 2 ? (len - 2) * 16 : 0;
        const std::uint64_t top = len == 1 ? words_[0] :
            (std::uint64_t(words_.back()) << 32) | words_[len-2];
        const unsigned bits = (len == 1 ? 32 : 64) - words::detail::leading_zeros(words_.back());
        std::uint64_t root = std::uint64_t(1) << ((bits + 1) / 2);
        for (;;) {
            const auto next = (root + top / root) / 2;
            if (next >= root) break;
            root = next;
        }
        if (len <= 2) {
            const auto rem = top - root * root;
            return {from_words({std::uint32_t(root)}),
                    from_words({std::uint32_t(rem), std::uint32_t(rem >> 32)})};
        }
        const auto seed = (root + 1) << (k % 32);
        std::vector<std::uint32_t> start(k / 32, 0);
        start.push_back(std::uint32_t(seed));
        if (seed >> 32) start.push_back(std::uint32_t(seed >> 32));
        BigUint x = from_words(std::move(start));
        while (true) {
            BigUint next = x.add(BigUint::divrem(*this, x).first);
            // Halve the sum by an in-place right shift: no division and
            // no floating point.
            std::vector<std::uint32_t>& w = next.words_;
            for (size_t i = 0; i < w.size(); ++i) {
                const std::uint64_t hi =
                        i + 1 < w.size() ? std::uint64_t(w[i + 1]) : 0;
                w[i] = static_cast<std::uint32_t>(
                        (w[i] >> 1) | ((hi & 1) << 31));
            }
            words::trim(w);
            if (next.compare(x) >= 0) {
                break;
            }
            x = std::move(next);
        }
        // r = n - s*s (n >= s*s holds at the fixed point).
        BigUint r = sub(x.square());
        return {std::move(x), std::move(r)};
    }

    static BigUint factorial(unsigned n)
    {
        if (n > 10000) throw std::domain_error("factorial limit");
        return product(2, n);
    }

private:
    static BigUint product(unsigned lo, unsigned hi)
    {
        if (hi < lo) return from_words({1});
        if (hi - lo <= 3) {
            // At most four factors <= 10000, so the leaf fits in u64.
            std::uint64_t v = 1;
            for (unsigned i = lo; i <= hi; ++i) v *= i;
            return from_words({std::uint32_t(v), std::uint32_t(v >> 32)});
        }
        const unsigned mid = lo + (hi-lo)/2;
        return product(lo, mid).mul(product(mid+1, hi));
    }

public:
    const std::vector<std::uint32_t>& words() const { return words_; }

private:
    std::vector<std::uint32_t> words_;
};

inline bool operator==(const BigUint& a, const BigUint& b)
{ return a.compare(b) == 0; }
inline bool operator!=(const BigUint& a, const BigUint& b)
{ return a.compare(b) != 0; }
inline bool operator<(const BigUint& a, const BigUint& b)
{ return a.compare(b) < 0; }
inline bool operator<=(const BigUint& a, const BigUint& b)
{ return a.compare(b) <= 0; }
inline bool operator>(const BigUint& a, const BigUint& b)
{ return a.compare(b) > 0; }
inline bool operator>=(const BigUint& a, const BigUint& b)
{ return a.compare(b) >= 0; }

// ---------------------------------------------------------------------------
// BigInt: sign-magnitude. sign_ is +1 or -1; zero is stored as positive
// sign with an empty magnitude. Decimal format accepts an optional leading
// '-' and normalizes "-0" to zero; spaces, '+', empty digit runs and
// non-digits are rejected.
// ---------------------------------------------------------------------------
class BigInt {
public:
    BigInt() = default;
    BigInt(const BigInt&) = default;
    BigInt& operator=(const BigInt&) = default;
    // Keep a moved-from negative value usable as canonical zero.
    BigInt(BigInt&& other) noexcept
        : sign_(std::exchange(other.sign_, 1)), mag_(std::move(other.mag_)) {}
    BigInt& operator=(BigInt&& other) noexcept
    {
        if (this != &other) {
            mag_ = std::move(other.mag_);
            sign_ = std::exchange(other.sign_, 1);
        }
        return *this;
    }

    static std::optional<BigInt> parse(const std::string& s)
    {
        if (s.empty()) {
            return std::nullopt;
        }
        const bool negative = s[0] == '-';
        const std::string digits = negative ? s.substr(1) : s;
        std::optional<BigUint> mag = BigUint::parse(digits);
        if (!mag) {
            return std::nullopt;
        }
        if (mag->is_zero()) {
            return BigInt(); // normalize "-0" to positive zero
        }
        BigInt out;
        out.mag_ = std::move(*mag);
        out.sign_ = negative ? -1 : 1;
        return out;
    }

    std::string to_string() const
    {
        const std::string mag = mag_.to_string();
        return (sign_ < 0 && !mag_.is_zero()) ? "-" + mag : mag;
    }

    // One sign byte, then minimal big-endian magnitude. Zero is 00 alone.
    static std::optional<BigInt> from_bytes(const std::uint8_t* data, size_t len)
    {
        if (!data || !len) return std::nullopt;
        if (len == 1 && data[0] == 0) return BigInt();
        if (len < 2 || (data[0] != 1 && data[0] != 255) || !data[1])
            return std::nullopt;
        using Word = std::uint32_t;
        std::vector<Word> words(1 + (len - 2) / sizeof(Word));
        for (size_t i = 0; i < len - 1; ++i)
            words[i / sizeof(Word)] |= Word(data[len - 1 - i]) << (8 * (i % sizeof(Word)));
        auto x = from_biguint(BigUint::from_words(std::move(words)));
        x.sign_ = data[0] == 1 ? 1 : -1;
        return x;
    }

    size_t byte_len() const
    {
        const auto& w = mag_.words();
        if (w.empty()) return 1;
        size_t len = 1 + (w.size() - 1) * sizeof(w[0]);
        for (auto high = w.back(); high; high >>= 8) ++len;
        return len;
    }

    bool write_bytes(std::uint8_t* data, size_t capacity) const
    {
        const auto len = byte_len();
        if (!data || capacity < len) return false;
        data[0] = is_zero() ? 0 : (sign_ < 0 ? 255 : 1);
        const auto& w = mag_.words();
        constexpr size_t width = sizeof(w[0]);
        for (size_t i = 0; i < len - 1; ++i)
            data[len - 1 - i] = std::uint8_t(w[i / width] >> (8 * (i % width)));
        return true;
    }

    std::vector<std::uint8_t> to_bytes() const
    {
        std::vector<std::uint8_t> out(byte_len());
        write_bytes(out.data(), out.size());
        return out;
    }

    enum class Encoding { UnsignedBE, UnsignedLE, SignedBE, SignedLE };

    static std::optional<BigInt> from_raw(const std::uint8_t* src, size_t len, Encoding mode)
    {
        if (!src || !len || len > PTRDIFF_MAX || unsigned(mode) > 3) return std::nullopt;
        const bool little = unsigned(mode) & 1;
        const bool neg = (unsigned(mode) & 2) && (src[little ? len-1 : 0] & 128);
        std::vector<std::uint8_t> bytes(len+1);
        unsigned carry = neg;
        for (size_t i = 0; i < len; ++i) {
            unsigned x = src[little ? i : len-1-i];
            if (neg) x = (x ^ 255) + carry;
            bytes[len-i] = std::uint8_t(x);
            carry = x >> 8;
        }
        size_t first = 1;
        while (first <= len && !bytes[first]) ++first;
        if (first > len) return BigInt();
        bytes[--first] = neg ? 255 : 1;
        return from_bytes(bytes.data()+first, bytes.size()-first);
    }

    std::optional<std::vector<std::uint8_t>> to_raw(Encoding mode, size_t width = 0) const
    {
        const bool neg = sign_ < 0;
        const bool signed_mode = unsigned(mode) & 2;
        if (unsigned(mode) > 3 || (neg && !signed_mode)) return std::nullopt;
        auto bytes = to_bytes();
        const auto pad = std::uint8_t(neg ? 255 : 0);
        bytes[0] = pad;
        if (neg) {
            unsigned carry = 1;
            for (size_t i = bytes.size(); --i;) {
                const unsigned x = (bytes[i] ^ 255) + carry;
                bytes[i] = std::uint8_t(x);
                carry = x >> 8;
            }
        }
        // Keep the extension byte only when the high bit would flip the sign.
        if (bytes.size() > 1 && (!signed_mode || bool(bytes[1] & 128) == neg))
            bytes.erase(bytes.begin());
        if (width && (width < bytes.size() || width > bytes.max_size())) return std::nullopt;
        if (width > bytes.size()) bytes.insert(bytes.begin(), width-bytes.size(), pad);
        if (unsigned(mode) & 1) std::reverse(bytes.begin(), bytes.end());
        return bytes;
    }

    static std::optional<BigInt> from_hex(const std::string& text)
    {
        const bool neg = !text.empty() && text[0] == '-';
        size_t i = neg ? 1 : 0;
        if (text.compare(i,2,"0x")==0 || text.compare(i,2,"0X")==0) i += 2;
        if (i == text.size()) return std::nullopt;
        std::vector<std::uint8_t> bytes;
        unsigned value = 0;
        for (; i < text.size(); ++i) {
            const char c = text[i];
            unsigned digit;
            if ('0' <= c && c <= '9') digit = c-'0';
            else if ('a' <= c && c <= 'f') digit = c-'a'+10;
            else if ('A' <= c && c <= 'F') digit = c-'A'+10;
            else return std::nullopt;
            value = (value << 4) | digit;
            if ((text.size()-i) & 1) {
                bytes.push_back(std::uint8_t(value));
                value = 0;
            }
        }
        auto x = from_raw(bytes.data(), bytes.size(), Encoding::UnsignedBE);
        if (neg && x && !x->is_zero()) x->sign_ = -1;
        return x;
    }

    std::string to_hex() const
    {
        if (is_zero()) return "0";
        const char* digits = "0123456789abcdef";
        auto bytes = to_bytes();
        std::string result = sign_ < 0 ? "-" : "";
        for (size_t i = 1; i < bytes.size(); ++i) {
            if (i > 1 || bytes[i] >= 16) result += digits[bytes[i] >> 4];
            result += digits[bytes[i] & 15];
        }
        return result;
    }

    int sign() const { return sign_; }
    const BigUint& magnitude() const { return mag_; }
    bool is_zero() const { return mag_.is_zero(); }

    int compare(const BigInt& other) const
    {
        if (sign_ != other.sign_) {
            if (is_zero()) {
                return 1; // positive zero vs a negative value
            }
            return sign_ < other.sign_ ? -1 : 1;
        }
        const int mag = mag_.compare(other.mag_);
        return sign_ < 0 ? -mag : mag;
    }

    BigInt add(const BigInt& other) const
    {
        if (sign_ == other.sign_) {
            BigInt out;
            out.mag_ = mag_.add(other.mag_);
            out.sign_ = out.mag_.is_zero() ? 1 : sign_;
            return out;
        }
        const int c = mag_.compare(other.mag_);
        if (c == 0) {
            return BigInt(); // equal magnitudes, opposite signs -> zero
        }
        BigInt out;
        if (c > 0) {
            out.mag_ = mag_.sub(other.mag_);
            out.sign_ = sign_;
        } else {
            out.mag_ = other.mag_.sub(mag_);
            out.sign_ = other.sign_;
        }
        return out;
    }

    BigInt sub(const BigInt& other) const
    {
        return add(other.neg());
    }

    BigInt neg() const
    {
        BigInt out = *this;
        if (!out.mag_.is_zero()) {
            out.sign_ = -out.sign_;
        }
        return out;
    }

    BigInt mul(const BigInt& other) const
    {
        BigInt out;
        out.mag_ = mag_.mul(other.mag_);
        out.sign_ = out.mag_.is_zero() ? 1 : sign_ * other.sign_;
        return out;
    }

    // Square of the value; the result is always nonnegative (sign +1).
    BigInt square() const
    {
        return from_biguint(mag_.square());
    }

    // Euclidean division with a nonnegative remainder: a == q*b + r with
    // 0 <= r < |b|. Divisor must be nonzero.
    std::pair<BigInt, BigUint> divrem(const BigInt& other) const
    {
        if (other.mag_.is_zero()) {
            throw std::domain_error("BigInt division by zero");
        }
        const auto [q0, r0] = BigUint::divrem(mag_, other.mag_);
        // A negative dividend with a nonzero remainder shifts both sides:
        // r = |b| - r0 and |q| = q0 + 1 (verified against integers.json).
        const bool adjust = sign_ < 0 && !r0.is_zero();
        BigUint r = adjust ? other.mag_.sub(r0) : r0;
        const BigUint one =
                BigUint::from_words(std::vector<std::uint32_t>{1});
        BigInt q;
        q.mag_ = adjust ? q0.add(one) : q0;
        const bool q_negative = (sign_ < 0) != (other.sign_ < 0);
        q.sign_ = q.mag_.is_zero() ? 1 : (q_negative ? -1 : 1);
        return {q, r};
    }

    // Requires a nonnegative value. Returns {s, r} with n == s*s + r.
    std::pair<BigInt, BigUint> sqrtrem() const
    {
        if (sign_ < 0) {
            throw std::domain_error("sqrtrem of a negative value");
        }
        auto [s, r] = mag_.sqrtrem();
        return {from_biguint(std::move(s)), std::move(r)};
    }

    // Truncate odd roots of negatives toward zero; remainder has input sign.
    std::pair<BigInt, BigInt> rootrem(std::uint32_t degree) const
    {
        if (!degree || (sign_ < 0 && degree % 2 == 0))
            throw std::domain_error("invalid root degree or sign");
        if (degree == 1 || is_zero()) return {*this, BigInt()};
        if (degree == 2) {
            auto [s, r] = sqrtrem();
            return {std::move(s), from_biguint(std::move(r))};
        }
        const auto& w = mag_.words();
        const size_t bits = w.size()*32 - words::detail::leading_zeros(w.back());
        std::vector<std::uint32_t> digits((bits-1)/degree/32 + 1, 0);
        // Keep a trial bit only when the exact power still fits.
        for (size_t i = (bits-1)/degree + 1; i-- > 0;) {
            const auto mask = std::uint32_t(1) << (i % 32);
            digits[i/32] |= mask;
            if (from_biguint(BigUint::from_words(digits)).pow(degree).mag_ > mag_)
                digits[i/32] ^= mask;
        }
        BigInt root = from_biguint(BigUint::from_words(std::move(digits)));
        root.sign_ = sign_;
        return {root, sub(root.pow(degree))};
    }

    static BigInt binomial(std::uint32_t n, std::uint32_t k)
    {
        if (k > n) return {};
        k = std::min(k, n-k);
        BigUint acc = BigUint::from_words({1});
        for (std::uint32_t i = 1; i <= k; ++i) {
            acc = BigUint::divrem(acc.mul(BigUint::from_words({n-k+i})),
                                  BigUint::from_words({i})).first;
        }
        return from_biguint(std::move(acc));
    }

    // Maintain (F(k), F(k+1)) while consuming index bits from the MSB.
    static BigInt fibonacci(std::uint32_t n)
    {
        BigUint a, b = BigUint::from_words({1});
        for (std::uint32_t mask = std::uint32_t(1) << 31; mask; mask >>= 1) {
            if (mask > n) continue;
            BigUint c = a.mul(b.add(b).sub(a));
            BigUint d = a.square().add(b.square());
            if (n & mask) {
                b = c.add(d);
                a = std::move(d);
            } else {
                a = std::move(c);
                b = std::move(d);
            }
        }
        return from_biguint(std::move(a));
    }

    static BigInt factorial(unsigned n)
    {
        return from_biguint(BigUint::factorial(n));
    }

    // Binary exponentiation by squaring; 0^0 == 1. An odd exponent of
    // a negative value yields a negative result.
    BigInt pow(std::uint32_t e) const
    {
        BigUint result = BigUint::from_words({1});
        BigUint base = mag_;
        std::uint32_t exp = e;
        while (exp != 0) {
            if ((exp & 1u) != 0) {
                result = result.mul(base);
            }
            exp >>= 1;
            if (exp != 0) {
                base = base.square();
            }
        }
        BigInt out = from_biguint(std::move(result));
        if (sign_ < 0 && (e & 1u)) out.sign_ = -1;
        return out;
    }

    // Python-semantics bitwise operations on sign-magnitude values.
    // and/or/xor run on sign-extended two's-complement words; a width of
    // max(bitlen) + 1 bits keeps every sign bit consistent.
    BigInt bit_and(const BigInt& other) const
    {
        return bitwise(other, 0);
    }

    BigInt bit_or(const BigInt& other) const
    {
        return bitwise(other, 1);
    }

    BigInt bit_xor(const BigInt& other) const
    {
        return bitwise(other, 2);
    }

    // ~x == -x - 1: a nonnegative magnitude grows by one, a negative one
    // shrinks by one; zero normalizes back to positive.
    BigInt bit_not() const
    {
        BigInt out;
        if (mag_.is_zero()) {
            out.sign_ = -1; // ~0 == -1
            out.mag_ = BigUint::from_words(std::vector<std::uint32_t>{1});
            return out;
        }
        std::vector<std::uint32_t> m = mag_.words();
        if (sign_ < 0) {
            // ~(-A) == A - 1 (A >= 1 here).
            for (size_t i = 0; i < m.size(); ++i) {
                if (m[i] != 0) {
                    --m[i];
                    break;
                }
                m[i] = 0xFFFFFFFFu;
            }
        } else {
            // ~A == -(A + 1).
            std::uint64_t carry = 1;
            for (size_t i = 0; i < m.size() && carry != 0; ++i) {
                const std::uint64_t t = std::uint64_t(m[i]) + carry;
                m[i] = static_cast<std::uint32_t>(t);
                carry = t >> 32;
            }
            if (carry != 0) {
                m.push_back(1);
            }
        }
        out.mag_ = BigUint::from_words(std::move(m));
        // ~A is negative; ~(A - 1) is nonnegative (zero stays canonical).
        out.sign_ = sign_ < 0 ? 1 : -1;
        return out;
    }

    // a << k == a * 2^k; the sign is preserved, zero stays canonical.
    BigInt shl(std::uint32_t k) const
    {
        auto m = mag_.words();
        buf_shl(m, k);
        BigInt out = from_biguint(BigUint::from_words(std::move(m)));
        out.sign_ = sign_;
        return out;
    }

    // Negative values round down iff a nonzero bit was discarded.
    BigInt shr(std::uint32_t k) const
    {
        auto m = mag_.words();
        const bool round = sign_ < 0 && buf_ctz(m) < k;
        buf_shr(m, k);
        if (round) m = words::add(m, {1});
        BigInt out = from_biguint(BigUint::from_words(std::move(m)));
        out.sign_ = sign_;
        return out;
    }

    // Stein on two owned magnitudes. Only a short native tail uses std::gcd.
    BigInt gcd(const BigInt& other) const
    {
        auto a = mag_.words();
        auto b = other.mag_.words();
        if (a.size() < b.size()) a.swap(b);
        if (b.empty()) return from_biguint(BigUint::from_words(std::move(a)));
        if (a.size() > b.size() + 2) {
            std::vector<std::uint32_t> q, r;
            words::divmod_words(a, b, q, r);
            if (r.empty()) return from_biguint(BigUint::from_words(std::move(b)));
            a.swap(r);
        }
        const size_t za = buf_ctz(a), zb = buf_ctz(b);
        buf_shr(a, za);
        buf_shr(b, zb);
        while (a.size() > 2 || b.size() > 2) {
            const int order = words::cmp(a, b);
            if (order == 0) break;
            if (order < 0) a.swap(b);
            buf_sub(a, b);
            buf_shr(a, buf_ctz(a));
        }
        if (a.size() <= 2) {
            const auto g = std::gcd(buf_to_u64(a), buf_to_u64(b));
            a.resize(1);
            a[0] = static_cast<std::uint32_t>(g);
            if (g >> 32) a.push_back(static_cast<std::uint32_t>(g >> 32));
        }
        buf_shl(a, std::min(za, zb));
        return from_biguint(BigUint::from_words(std::move(a)));
    }

    // lcm = (|a| / gcd) * |b| with the division first to bound the
    // intermediate; lcm(x, 0) == lcm(0, x) == 0. Nonnegative result.
    BigInt lcm(const BigInt& other) const
    {
        if (mag_.is_zero() || other.mag_.is_zero()) {
            return from_biguint(BigUint());
        }
        // Release the GCD work buffer before allocating the product.
        const BigUint q = BigUint::divrem(mag_, gcd(other).mag_).first;
        return from_biguint(q.mul(other.mag_));
    }

    static BigInt from_biguint(BigUint v)
    {
        BigInt out;
        out.mag_ = std::move(v);
        out.sign_ = 1;
        return out;
    }

private:
    int sign_ = 1;
    BigUint mag_;

    // Internal helpers for the bitwise operations; not part of the API.
    static size_t bit_length(const BigUint& m);
    static std::vector<std::uint32_t> bit_ext(const BigInt& x, size_t nw);
    BigInt bitwise(const BigInt& other, int mode) const;

    // Internal helpers for the in-place binary gcd; not part of the API.
    static size_t buf_ctz(const std::vector<std::uint32_t>& v);
    static void buf_shr(std::vector<std::uint32_t>& v, size_t k);
    static void buf_sub(std::vector<std::uint32_t>& a,
            const std::vector<std::uint32_t>& b);
    static void buf_shl(std::vector<std::uint32_t>& v, size_t k);
    static std::uint64_t buf_to_u64(const std::vector<std::uint32_t>& v);
};

inline bool operator==(const BigInt& a, const BigInt& b)
{ return a.compare(b) == 0; }
inline bool operator!=(const BigInt& a, const BigInt& b)
{ return a.compare(b) != 0; }
inline bool operator<(const BigInt& a, const BigInt& b)
{ return a.compare(b) < 0; }
inline bool operator<=(const BigInt& a, const BigInt& b)
{ return a.compare(b) <= 0; }
inline bool operator>(const BigInt& a, const BigInt& b)
{ return a.compare(b) > 0; }
inline bool operator>=(const BigInt& a, const BigInt& b)
{ return a.compare(b) >= 0; }

// Out-of-class definitions of BigInt's internal binary-gcd helpers; still
// private to the class.

inline size_t BigInt::buf_ctz(const std::vector<std::uint32_t>& v)
{
    for (size_t i = 0; i < v.size(); ++i) {
        if (v[i] != 0) {
#if defined(__GNUC__) || defined(__clang__)
            return i * 32 + __builtin_ctz(v[i]);
#else
            size_t bits = i * 32;
            for (auto x = v[i]; !(x & 1); x >>= 1) ++bits;
            return bits;
#endif
        }
    }
    return 0;
}

inline void BigInt::buf_shr(std::vector<std::uint32_t>& v, size_t k)
{
    if (k == 0) {
        return;
    }
    const size_t total = v.size() * 32;
    if (k >= total) {
        v.clear();
        return;
    }
    const size_t ws = k / 32;
    const unsigned bs = k % 32;
    for (size_t i = 0; i + ws < v.size(); ++i) {
        std::uint32_t out = v[i + ws] >> bs;
        if (bs != 0 && i + ws + 1 < v.size()) {
            out |= v[i + ws + 1] << (32 - bs);
        }
        v[i] = out;
    }
    v.resize(v.size() - ws);
    words::trim(v);
}

// Requires a >= b.
inline void BigInt::buf_sub(std::vector<std::uint32_t>& a,
        const std::vector<std::uint32_t>& b)
{
    std::uint64_t borrow = 0;
    for (size_t i = 0; i < a.size(); ++i) {
        const std::uint64_t x = std::uint64_t(a[i]);
        const std::uint64_t y = (i < b.size() ? std::uint64_t(b[i])
                                              : std::uint64_t(0))
                + borrow;
        a[i] = static_cast<std::uint32_t>(x - y);
        borrow = x < y ? 1 : 0;
    }
    words::trim(a);
}

inline void BigInt::buf_shl(std::vector<std::uint32_t>& v, size_t k)
{
    if (v.empty() || k == 0) {
        return;
    }
    const size_t ws = k / 32;
    const unsigned bs = k % 32;
    v.insert(v.begin(), ws, std::uint32_t(0));
    if (bs != 0) {
        std::uint32_t carry = 0;
        for (size_t i = 0; i < v.size(); ++i) {
            const std::uint32_t cur = v[i];
            v[i] = (cur << bs) | carry;
            carry = cur >> (32 - bs);
        }
        if (carry) v.push_back(carry);
    }
    words::trim(v);
}

inline std::uint64_t BigInt::buf_to_u64(const std::vector<std::uint32_t>& v)
{
    // Requires v.size() <= 2.
    const std::uint64_t lo = v.empty() ? 0 : v[0];
    const std::uint64_t hi = v.size() > 1 ? v[1] : 0;
    return lo | (hi << 32);
}

// Bit length of a magnitude: 0 for zero.
inline size_t BigInt::bit_length(const BigUint& m)
{
    if (m.is_zero()) {
        return 0;
    }
    const std::vector<std::uint32_t>& w = m.words();
    return (w.size() - 1) * 32
            + (32 - words::detail::leading_zeros(w.back()));
}

// Sign-extended two's-complement words of x in nw words: nonnegative
// values pad with zeros; -A pads the complement of A - 1 with ones.
inline std::vector<std::uint32_t> BigInt::bit_ext(const BigInt& x, size_t nw)
{
    std::vector<std::uint32_t> v(nw, 0);
    if (x.sign_ < 0) {
        std::vector<std::uint32_t> m = x.mag_.words();
        for (size_t i = 0; i < m.size(); ++i) { // A >= 1: the borrow ends
            if (m[i] != 0) {
                --m[i];
                break;
            }
            m[i] = 0xFFFFFFFFu;
        }
        for (size_t i = 0; i < m.size() && i < nw; ++i) {
            v[i] = m[i];
        }
        for (size_t i = 0; i < nw; ++i) {
            v[i] = ~v[i];
        }
        return v;
    }
    const std::vector<std::uint32_t>& w = x.mag_.words();
    for (size_t i = 0; i < w.size() && i < nw; ++i) {
        v[i] = w[i];
    }
    return v;
}

// mode: 0 = and, 1 = or, 2 = xor, over sign-extended words.
inline BigInt BigInt::bitwise(const BigInt& other, int mode) const
{
    const size_t la = bit_length(mag_);
    const size_t lb = bit_length(other.mag_);
    const size_t width = (la > lb ? la : lb) + 1;
    const size_t nw = (width + 31) / 32;
    const std::vector<std::uint32_t> pa = bit_ext(*this, nw);
    const std::vector<std::uint32_t> pb = bit_ext(other, nw);
    std::vector<std::uint32_t> r(nw, 0);
    for (size_t i = 0; i < nw; ++i) {
        r[i] = mode == 0 ? (pa[i] & pb[i])
             : mode == 1 ? (pa[i] | pb[i])
                         : (pa[i] ^ pb[i]);
    }
    // The top bit decides the sign; a negative result converts back
    // through two's-complement negation (~r + 1).
    if ((r[nw - 1] & 0x80000000u) == 0) {
        return from_biguint(BigUint::from_words(std::move(r)));
    }
    std::uint64_t carry = 1;
    for (size_t i = 0; i < nw; ++i) {
        const std::uint64_t t = std::uint64_t(~r[i]) + carry;
        r[i] = static_cast<std::uint32_t>(t);
        carry = t >> 32;
    }
    // carry is zero: the magnitude of a negative nw-bit value fits.
    BigInt out;
    out.mag_ = BigUint::from_words(std::move(r));
    out.sign_ = out.mag_.is_zero() ? 1 : -1;
    return out;
}

} // namespace razryad
