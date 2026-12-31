//! Razryad Core v1: standalone BigUint/BigInt, sign-magnitude.
//!
//! The word layer (words.rs) is reused exactly as provided; the magnitude
//! algorithms mirror the C++ translation of the same routines. No unsafe
//! code, no external dependencies, no RSA/FFT.

#![forbid(unsafe_code)]

pub mod karatsuba;
mod words;

use std::cmp::Ordering;
use std::fmt;

use std::str::FromStr;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Encoding {
    UnsignedBE,
    UnsignedLE,
    SignedBE,
    SignedLE,
}

/// Error type for decimal parsing failures.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct ParseError;

impl fmt::Display for ParseError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("invalid integer literal")
    }
}

impl std::error::Error for ParseError {}

const BASE: u64 = 1_000_000_000;
const FACTORIAL_MAX: u32 = 10_000;

/// Unsigned magnitude. Canonical sign-magnitude storage: a private word
/// vector with no leading zero words; the empty vector denotes zero.
#[derive(Clone, PartialEq, Eq)]
pub struct BigUint {
    words: Vec<u32>,
}

impl BigUint {
    /// Zero (empty canonical magnitude).
    pub fn zero() -> Self {
        Self { words: Vec::new() }
    }

    pub fn is_zero(&self) -> bool {
        self.words.is_empty()
    }

    /// Build from words, trimming leading zero words.
    pub fn from_words(mut words: Vec<u32>) -> Self {
        words::trim(&mut words);
        Self { words }
    }

    pub fn words(&self) -> &[u32] {
        &self.words
    }

    /// Digits only (no sign, no spaces); leading zeros normalize away.
    /// Garbage yields None.
    pub fn parse(s: &str) -> Option<Self> {
        if s.is_empty() || !s.bytes().all(|c| c.is_ascii_digit()) {
            return None;
        }
        let base = Self::from_words(vec![BASE as u32]);
        let mut out = Self::zero();
        let n = s.len();
        // Right-aligned chunks of nine digits; the first chunk is short
        // unless n is a multiple of nine.
        let first = if n % 9 == 0 { 9 } else { n % 9 };
        let mut i = 0;
        let mut take = first;
        while i < n {
            let mut chunk: u64 = 0;
            for b in s[i..i + take].bytes() {
                chunk = chunk * 10 + u64::from(b - b'0');
            }
            i += take;
            take = 9;
            out = out.mul(&base).add(&Self::from_words(vec![chunk as u32]));
        }
        Some(out)
    }

    /// Canonical decimal string.
    pub fn to_dec(&self) -> String {
        if self.words.is_empty() {
            return String::from("0");
        }
        let base = Self::from_words(vec![BASE as u32]);
        let mut rest = self.clone();
        let mut parts: Vec<String> = Vec::new();
        while !rest.words.is_empty() {
            let (q, r) = words::divmod::<true>(&rest.words, &base.words);
            let mut part = r.first().copied().unwrap_or(0).to_string();
            if !q.is_empty() {
                // Not the most significant chunk: pad to nine digits.
                while part.len() < 9 {
                    part.insert(0, '0');
                }
            }
            parts.push(part);
            rest = Self::from_words(q);
        }
        parts.reverse();
        parts.concat()
    }

    pub fn cmp_words(&self, other: &Self) -> Ordering {
        words::cmp(&self.words, &other.words)
    }

    pub fn add(&self, other: &Self) -> Self {
        Self {
            words: words::add(&self.words, &other.words),
        }
    }

    /// Requires self >= other; None otherwise.
    pub fn sub(&self, other: &Self) -> Option<Self> {
        if self.cmp_words(other) == Ordering::Less {
            return None;
        }
        Some(Self {
            words: words::sub(&self.words, &other.words),
        })
    }

    /// Schoolbook product, one output buffer and a 64-bit carry.
    pub fn mul(&self, other: &Self) -> Self {
        if self.words.is_empty() || other.words.is_empty() {
            return Self::zero();
        }
        // Multiplication is commutative: iterate the shorter operand
        // outside so the outer loop stays short.
        let (outer, inner) = if other.words.len() < self.words.len() {
            (&other.words, &self.words)
        } else {
            (&self.words, &other.words)
        };
        let mut out = vec![0u32; outer.len() + inner.len()];
        for (i, &x) in outer.iter().enumerate() {
            let mut carry = 0u64;
            for (slot, &y) in out[i..i + inner.len()].iter_mut().zip(inner) {
                let cur = u64::from(*slot) + u64::from(x) * u64::from(y) + carry;
                *slot = cur as u32;
                carry = cur >> 32;
            }
            // The previous row ends one word earlier.
            out[i + inner.len()] = carry as u32;
        }
        Self::from_words(out)
    }

    /// Accumulate i < j once, then double and add the diagonal in one pass.
    pub fn square(&self) -> Self {
        let n = self.words.len();
        let mut out = vec![0u32; 2 * n];
        for i in 0..n.saturating_sub(1) {
            let mut carry = 0u64;
            let x = u64::from(self.words[i]);
            for (slot, &y) in out[2 * i + 1..i + n].iter_mut().zip(&self.words[i + 1..]) {
                let t = x * u64::from(y) + u64::from(*slot) + carry;
                *slot = t as u32;
                carry = t >> 32;
            }
            out[i + n] = carry as u32;
        }
        let mut carry = 0u64;
        for (pair, &x) in out.chunks_exact_mut(2).zip(&self.words) {
            let d = u64::from(x) * u64::from(x);
            let lo = 2 * u64::from(pair[0]) + (d & 0xffff_ffff) + carry;
            let hi = 2 * u64::from(pair[1]) + (d >> 32) + (lo >> 32);
            pair[0] = lo as u32;
            pair[1] = hi as u32;
            carry = hi >> 32;
        }
        Self::from_words(out)
    }

    /// Divisor must be nonzero. None signals division by zero.
    pub fn divrem(&self, other: &Self) -> Option<(Self, Self)> {
        if other.words.is_empty() {
            return None;
        }
        let (q, r) = words::divmod::<true>(&self.words, &other.words);
        Some((Self::from_words(q), Self::from_words(r)))
    }

    /// Integer square root with remainder: n == s*s + r, 0 <= r <= 2*s.
    pub fn sqrtrem(&self) -> (Self, Self) {
        if self.words.is_empty() {
            return (Self::zero(), Self::zero());
        }
        // n = top * 2^(2k) + low. Round the prefix root up strictly.
        let len = self.words.len();
        let k = len.saturating_sub(2) * 16;
        let top = if len == 1 {
            u64::from(self.words[0])
        } else {
            (u64::from(self.words[len - 1]) << 32) | u64::from(self.words[len - 2])
        };
        let mut root = 1u64 << ((65 - top.leading_zeros()) / 2);
        loop {
            let next = (root + top / root) / 2;
            if next >= root {
                break;
            }
            root = next;
        }
        if len <= 2 {
            let rem = top - root * root;
            return (
                Self::from_words(vec![root as u32]),
                Self::from_words(vec![rem as u32, (rem >> 32) as u32]),
            );
        }
        let seed = (root + 1) << (k % 32);
        let mut start = vec![0u32; k / 32];
        start.push(seed as u32);
        if seed >> 32 != 0 {
            start.push((seed >> 32) as u32);
        }
        let mut x = Self::from_words(start);
        loop {
            // Newton iteration from above: x_{k+1} = (x_k + n/x_k) / 2.
            let (q, _) = self.divrem(&x).expect("x is positive");
            let mut next = x.add(&q);
            // Halve the sum by an in-place right shift: no division and
            // no floating point.
            for i in 0..next.words.len() {
                let hi = if i + 1 < next.words.len() {
                    next.words[i + 1]
                } else {
                    0
                };
                next.words[i] = (next.words[i] >> 1) | ((hi & 1) << 31);
            }
            words::trim(&mut next.words);
            if next.cmp_words(&x) != Ordering::Less {
                break;
            }
            x = next;
        }
        // r = n - s*s (n >= s*s holds at the fixed point).
        let r = self.sub(&x.square()).expect("n >= s*s");
        (x, r)
    }

    /// n! for 0 <= n <= FACTORIAL_MAX; None beyond the bound.
    pub fn factorial(n: u32) -> Option<Self> {
        if n > FACTORIAL_MAX {
            return None;
        }
        fn product(lo: u32, hi: u32) -> BigUint {
            if hi < lo {
                return BigUint::from_words(vec![1]);
            }
            if hi - lo <= 3 {
                // At most four factors <= 10000.
                let v: u64 = (lo..=hi).map(u64::from).product();
                return BigUint::from_words(vec![v as u32, (v >> 32) as u32]);
            }
            let mid = lo + (hi - lo) / 2;
            product(lo, mid).mul(&product(mid + 1, hi))
        }
        Some(product(2, n))
    }
}

impl fmt::Display for BigUint {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.to_dec())
    }
}

impl FromStr for BigUint {
    type Err = ParseError;
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        Self::parse(s).ok_or(ParseError)
    }
}

impl Ord for BigUint {
    fn cmp(&self, other: &Self) -> Ordering {
        self.cmp_words(other)
    }
}

impl PartialOrd for BigUint {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

impl std::ops::Add for BigUint {
    type Output = Self;
    fn add(self, other: Self) -> Self {
        Self::add(&self, &other)
    }
}

impl std::ops::Mul for BigUint {
    type Output = Self;
    fn mul(self, other: Self) -> Self {
        Self::mul(&self, &other)
    }
}

/// Signed integer, sign-magnitude. sign is +1 or -1; zero is stored as
/// positive sign with an empty magnitude. Decimal format accepts an
/// optional leading '-' and normalizes "-0" to zero.
#[derive(Clone, PartialEq, Eq)]
pub struct BigInt {
    sign: i8,
    mag: BigUint,
}

impl BigInt {
    pub fn zero() -> Self {
        Self {
            sign: 1,
            mag: BigUint::zero(),
        }
    }

    pub fn is_zero(&self) -> bool {
        self.mag.is_zero()
    }

    /// One sign byte, then minimal big-endian magnitude. Zero is 00 alone.
    pub fn from_bytes(data: &[u8]) -> Option<Self> {
        if data == [0] {
            return Some(Self::zero());
        }
        let (&tag, mag) = data.split_first()?;
        if !matches!(tag, 1 | 255) || *mag.first()? == 0 {
            return None;
        }
        let words = mag
            .rchunks(core::mem::size_of::<u32>())
            .map(|chunk| chunk.iter().fold(0u32, |x, &b| (x << 8) | b as u32))
            .collect();
        Some(Self {
            sign: if tag == 1 { 1 } else { -1 },
            mag: BigUint::from_words(words),
        })
    }

    pub fn byte_len(&self) -> usize {
        let w = self.mag.words();
        w.last().map_or(1, |top| {
            1 + core::mem::size_of_val(w) - top.leading_zeros() as usize / 8
        })
    }

    pub fn write_bytes(&self, out: &mut [u8]) -> Option<usize> {
        let len = self.byte_len();
        let data = out.get_mut(..len)?;
        data[0] = if self.is_zero() {
            0
        } else if self.sign < 0 {
            255
        } else {
            1
        };
        let bytes = self.mag.words().iter().flat_map(|w| w.to_le_bytes());
        for (dst, b) in data[1..].iter_mut().rev().zip(bytes) {
            *dst = b;
        }
        Some(len)
    }

    pub fn to_bytes(&self) -> Vec<u8> {
        let mut out = vec![0; self.byte_len()];
        self.write_bytes(&mut out).expect("exact size");
        out
    }

    pub fn from_raw(data: &[u8], mode: Encoding) -> Option<Self> {
        use Encoding::*;
        let mut bytes = data.to_vec();
        if matches!(mode, UnsignedLE | SignedLE) {
            bytes.reverse();
        }
        let negative = matches!(mode, SignedLE | SignedBE) && *bytes.first()? >= 128;
        if bytes.is_empty() {
            return None;
        }
        if negative {
            Self::complement(&mut bytes);
        }
        match bytes.iter().position(|&b| b != 0) {
            None => Some(Self::zero()),
            Some(first) => {
                let mut frame = vec![if negative { 255 } else { 1 }];
                frame.extend_from_slice(&bytes[first..]);
                Self::from_bytes(&frame)
            }
        }
    }

    fn complement(bytes: &mut [u8]) {
        let mut carry = true;
        for b in bytes.iter_mut().rev() {
            (*b, carry) = (!*b).overflowing_add(carry as u8);
        }
    }

    /// None selects minimal length, Some(n) exactly n bytes without truncation.
    pub fn to_raw(&self, mode: Encoding, width: Option<usize>) -> Option<Vec<u8>> {
        use Encoding::*;
        let signed = matches!(mode, SignedBE | SignedLE);
        let negative = self.sign < 0;
        if negative && !signed {
            return None;
        }
        let mut bytes = self.to_bytes();
        bytes.remove(0);
        if negative {
            Self::complement(&mut bytes);
        }
        let pad = if negative { 255 } else { 0 };
        let extend = bytes.is_empty() || (signed && (bytes[0] >= 128) != negative);
        let min = bytes.len() + usize::from(extend);
        let len = width.unwrap_or(min);
        if len < min {
            return None;
        }
        bytes.reverse();
        bytes.try_reserve_exact(len - bytes.len()).ok()?;
        bytes.resize(len, pad);
        if matches!(mode, UnsignedBE | SignedBE) {
            bytes.reverse();
        }
        Some(bytes)
    }

    pub fn from_hex(text: &str) -> Option<Self> {
        let digits = text.strip_prefix('-').unwrap_or(text);
        let digits = digits
            .strip_prefix("0x")
            .or_else(|| digits.strip_prefix("0X"))
            .unwrap_or(digits);
        if digits.is_empty() || !digits.bytes().all(|c| c.is_ascii_hexdigit()) {
            return None;
        }
        let mut bytes = Vec::new();
        for pair in digits.as_bytes().rchunks(2) {
            bytes.push(u8::from_str_radix(std::str::from_utf8(pair).ok()?, 16).ok()?);
        }
        let mut x = Self::from_raw(&bytes, Encoding::UnsignedLE)?;
        if text.starts_with('-') && !x.is_zero() {
            x.sign = -1;
        }
        Some(x)
    }

    pub fn to_hex(&self) -> String {
        if self.is_zero() {
            return String::from("0");
        }
        let bytes = self.to_bytes();
        let mut text = String::new();
        if self.sign < 0 {
            text.push('-');
        }
        for (i, &b) in bytes[1..].iter().enumerate() {
            if i != 0 || b >= 16 {
                text.push(b"0123456789abcdef"[(b >> 4) as usize] as char);
            }
            text.push(b"0123456789abcdef"[(b & 15) as usize] as char);
        }
        text
    }

    pub fn sign(&self) -> i8 {
        self.sign
    }

    pub fn magnitude(&self) -> &BigUint {
        &self.mag
    }

    /// Wrap a magnitude as a nonnegative BigInt.
    pub fn from_magnitude(mag: BigUint) -> Self {
        Self { sign: 1, mag }
    }

    /// Optional leading '-', digits only; "-0" normalizes to zero.
    /// Garbage yields None.
    pub fn parse(s: &str) -> Option<Self> {
        if s.is_empty() {
            return None;
        }
        let (negative, digits) = match s.strip_prefix('-') {
            Some(rest) => (true, rest),
            None => (false, s),
        };
        let mag = BigUint::parse(digits)?;
        if mag.is_zero() {
            return Some(Self::zero());
        }
        Some(Self {
            sign: if negative { -1 } else { 1 },
            mag,
        })
    }

    pub fn to_dec(&self) -> String {
        let mag = self.mag.to_dec();
        if self.sign < 0 && !self.mag.is_zero() {
            format!("-{mag}")
        } else {
            mag
        }
    }

    pub fn cmp_big(&self, other: &Self) -> Ordering {
        if self.sign != other.sign {
            if self.is_zero() {
                // Positive zero vs a negative value.
                return Ordering::Greater;
            }
            return self.sign.cmp(&other.sign);
        }
        let mag = self.mag.cmp_words(&other.mag);
        if self.sign < 0 {
            mag.reverse()
        } else {
            mag
        }
    }

    pub fn add(&self, other: &Self) -> Self {
        if self.sign == other.sign {
            let mag = self.mag.add(&other.mag);
            let sign = if mag.is_zero() { 1 } else { self.sign };
            Self { sign, mag }
        } else {
            match self.mag.cmp_words(&other.mag) {
                Ordering::Equal => Self::zero(),
                Ordering::Greater => Self {
                    sign: self.sign,
                    mag: self.mag.sub(&other.mag).expect("self magnitude >= other"),
                },
                Ordering::Less => Self {
                    sign: other.sign,
                    mag: other.mag.sub(&self.mag).expect("other magnitude >= self"),
                },
            }
        }
    }

    pub fn sub(&self, other: &Self) -> Self {
        self.add(&other.neg())
    }

    pub fn neg(&self) -> Self {
        if self.mag.is_zero() {
            return Self::zero();
        }
        Self {
            sign: -self.sign,
            mag: self.mag.clone(),
        }
    }

    pub fn mul(&self, other: &Self) -> Self {
        let mag = self.mag.mul(&other.mag);
        let sign = if mag.is_zero() {
            1
        } else {
            self.sign * other.sign
        };
        Self { sign, mag }
    }

    /// Square of the value; the result is always nonnegative (sign +1).
    pub fn square(&self) -> Self {
        Self::from_magnitude(self.mag.square())
    }

    /// Euclidean division with a nonnegative remainder: a == q*b + r with
    /// 0 <= r < |b|. None signals a zero divisor.
    pub fn divrem(&self, other: &Self) -> Option<(Self, BigUint)> {
        if other.mag.is_zero() {
            return None;
        }
        let (q0, r0) = self.mag.divrem(&other.mag)?;
        // A negative dividend with a nonzero remainder shifts both sides:
        // r = |b| - r0 and |q| = q0 + 1.
        let adjust = self.sign < 0 && !r0.is_zero();
        let r = if adjust {
            other.mag.sub(&r0).expect("|b| > r0")
        } else {
            r0
        };
        let qmag = if adjust {
            q0.add(&BigUint::from_words(vec![1]))
        } else {
            q0
        };
        let q_negative = (self.sign < 0) != (other.sign < 0);
        let sign = if qmag.is_zero() || !q_negative { 1 } else { -1 };
        Some((Self { sign, mag: qmag }, r))
    }

    /// Requires a nonnegative value. Returns (s, r) with n == s*s + r.
    /// None signals the domain error (negative input).
    pub fn sqrtrem(&self) -> Option<(Self, BigUint)> {
        if self.sign < 0 {
            return None;
        }
        let (s, r) = self.mag.sqrtrem();
        Some((Self::from_magnitude(s), r))
    }

    /// Odd negative roots truncate toward zero; the remainder has input sign.
    pub fn rootrem(&self, degree: u32) -> Option<(Self, Self)> {
        if degree == 0 || (self.sign < 0 && degree % 2 == 0) {
            return None;
        }
        if degree == 1 || self.is_zero() {
            return Some((self.clone(), Self::zero()));
        }
        if degree == 2 {
            let (s, r) = self.sqrtrem()?;
            return Some((s, Self::from_magnitude(r)));
        }
        let w = self.mag.words();
        let bits = w.len() * 32 - w.last()?.leading_zeros() as usize;
        let high = (bits - 1) / degree as usize;
        let mut digits = vec![0u32; high / 32 + 1];
        for i in (0..=high).rev() {
            let mask = 1u32 << (i % 32);
            digits[i / 32] |= mask;
            let trial = Self::from_magnitude(BigUint::from_words(digits.clone()));
            if trial.pow(degree).mag > self.mag {
                digits[i / 32] ^= mask;
            }
        }
        let root = Self {
            sign: self.sign,
            mag: BigUint::from_words(digits),
        };
        let rem = self.sub(&root.pow(degree));
        Some((root, rem))
    }

    pub fn binomial(n: u32, k: u32) -> Self {
        if k > n {
            return Self::zero();
        }
        let k = k.min(n - k);
        let mut acc = BigUint::from_words(vec![1]);
        for i in 1..=k {
            acc = acc
                .mul(&BigUint::from_words(vec![n - k + i]))
                .divrem(&BigUint::from_words(vec![i]))
                .expect("positive index")
                .0;
        }
        Self::from_magnitude(acc)
    }

    /// Fast doubling with state (F(k), F(k+1)).
    pub fn fibonacci(n: u32) -> Self {
        let mut a = BigUint::zero();
        let mut b = BigUint::from_words(vec![1]);
        for i in (0..32 - n.leading_zeros()).rev() {
            let c = a.mul(&b.add(&b).sub(&a).expect("2F(k+1) >= F(k)"));
            let d = a.square().add(&b.square());
            (a, b) = if (n >> i) & 1 == 1 {
                let sum = c.add(&d);
                (d, sum)
            } else {
                (c, d)
            };
        }
        Self::from_magnitude(a)
    }

    /// n! for 0 <= n <= FACTORIAL_MAX; None beyond the bound.
    pub fn factorial(n: u32) -> Option<Self> {
        BigUint::factorial(n).map(Self::from_magnitude)
    }

    /// Binary exponentiation by squaring; 0^0 == 1. An odd exponent of
    /// a negative value yields a negative result.
    pub fn pow(&self, e: u32) -> Self {
        let one = BigUint::from_words(vec![1]);
        let mut result = one;
        let mut base = self.mag.clone();
        let mut exp = e;
        while exp != 0 {
            if exp & 1 == 1 {
                result = result.mul(&base);
            }
            exp >>= 1;
            if exp != 0 {
                base = base.square();
            }
        }
        Self {
            sign: if e & 1 == 1 { self.sign } else { 1 },
            mag: result,
        }
    }

    // Python-semantics bitwise operations on sign-magnitude values.
    // and/or/xor run on sign-extended two's-complement words; a width of
    // max(bitlen) + 1 bits keeps every sign bit consistent.
    pub fn bit_and(&self, other: &Self) -> Self {
        self.bitwise(other, 0)
    }

    pub fn bit_or(&self, other: &Self) -> Self {
        self.bitwise(other, 1)
    }

    pub fn bit_xor(&self, other: &Self) -> Self {
        self.bitwise(other, 2)
    }

    /// ~x == -x - 1: a nonnegative magnitude grows by one, a negative one
    /// shrinks by one; zero normalizes back to positive.
    pub fn bit_not(&self) -> Self {
        if self.mag.is_zero() {
            // ~0 == -1
            return Self {
                sign: -1,
                mag: BigUint::from_words(vec![1]),
            };
        }
        let mut m = self.mag.words().to_vec();
        if self.sign < 0 {
            // ~(-A) == A - 1 (A >= 1 here).
            for w in m.iter_mut() {
                if *w != 0 {
                    *w -= 1;
                    break;
                }
                *w = u32::MAX;
            }
        } else {
            // ~A == -(A + 1).
            let mut carry = 1u64;
            for slot in m.iter_mut() {
                if carry == 0 {
                    break;
                }
                let t = u64::from(*slot) + carry;
                *slot = t as u32;
                carry = t >> 32;
            }
            if carry != 0 {
                m.push(1);
            }
        }
        // ~A is negative; ~(A - 1) is nonnegative (zero stays canonical).
        let sign = if self.sign < 0 { 1 } else { -1 };
        Self {
            sign,
            mag: BigUint::from_words(m),
        }
    }

    /// a << k == a * 2^k; the sign is preserved, zero stays canonical.
    pub fn shl(&self, k: u32) -> Self {
        let mut out = self.clone();
        Self::buf_shl(&mut out.mag.words, k as usize);
        out
    }

    /// Negative values round down iff a nonzero bit was discarded.
    pub fn shr(&self, k: u32) -> Self {
        let mut out = self.clone();
        let m = &mut out.mag.words;
        let round = self.sign < 0 && Self::buf_ctz(m) < k as usize;
        Self::buf_shr(m, k as usize);
        if round {
            *m = words::add(m, &[1]);
        }
        out
    }

    /// Nonnegative binary gcd. gcd(0, 0) = 0.
    pub fn gcd(&self, other: &Self) -> Self {
        let mut a = self.mag.words().to_vec();
        let mut b = other.mag.words().to_vec();
        if a.len() < b.len() {
            std::mem::swap(&mut a, &mut b);
        }
        if b.is_empty() {
            return Self::from_magnitude(BigUint::from_words(a));
        }
        if a.len() > b.len() + 2 {
            a = words::divmod::<false>(&a, &b).1;
            if a.is_empty() {
                return Self::from_magnitude(BigUint::from_words(b));
            }
        }
        let za = Self::buf_ctz(&a);
        let zb = Self::buf_ctz(&b);
        Self::buf_shr(&mut a, za);
        Self::buf_shr(&mut b, zb);
        while a.len() > 2 || b.len() > 2 {
            match words::cmp(&a, &b) {
                Ordering::Equal => break,
                Ordering::Less => std::mem::swap(&mut a, &mut b),
                Ordering::Greater => {}
            }
            Self::buf_sub(&mut a, &b);
            let k = Self::buf_ctz(&a);
            Self::buf_shr(&mut a, k);
        }
        if a.len() <= 2 {
            let g = Self::gcd_u64(Self::buf_to_u64(&a), Self::buf_to_u64(&b));
            a.truncate(1);
            a[0] = g as u32;
            if g >> 32 != 0 {
                a.push((g >> 32) as u32);
            }
        }
        Self::buf_shl(&mut a, za.min(zb));
        Self::from_magnitude(BigUint::from_words(a))
    }

    // Bit length of a magnitude: 0 for zero.
    fn bit_length(m: &BigUint) -> usize {
        match m.words().last() {
            Some(&w) => (m.words().len() - 1) * 32 + (32 - w.leading_zeros() as usize),
            None => 0,
        }
    }

    // Sign-extended two's-complement words of x in nw words: nonnegative
    // values pad with zeros; -A pads the complement of A - 1 with ones.
    fn bit_ext(x: &Self, nw: usize) -> Vec<u32> {
        let mut v = vec![0u32; nw];
        if x.sign < 0 {
            let mut m = x.mag.words().to_vec();
            for w in m.iter_mut() {
                // A >= 1: the borrow ends.
                if *w != 0 {
                    *w -= 1;
                    break;
                }
                *w = u32::MAX;
            }
            for (slot, &w) in v.iter_mut().zip(m.iter()) {
                *slot = w;
            }
            for slot in v.iter_mut() {
                *slot = !*slot;
            }
            return v;
        }
        for (slot, &w) in v.iter_mut().zip(x.mag.words().iter()) {
            *slot = w;
        }
        v
    }

    // mode: 0 = and, 1 = or, 2 = xor, over sign-extended words.
    fn bitwise(&self, other: &Self, mode: u8) -> Self {
        let la = Self::bit_length(&self.mag);
        let lb = Self::bit_length(&other.mag);
        let width = la.max(lb) + 1;
        let nw = (width + 31) / 32;
        let pa = Self::bit_ext(self, nw);
        let pb = Self::bit_ext(other, nw);
        let mut r = Vec::with_capacity(nw);
        for i in 0..nw {
            r.push(match mode {
                0 => pa[i] & pb[i],
                1 => pa[i] | pb[i],
                _ => pa[i] ^ pb[i],
            });
        }
        // The top bit decides the sign; a negative result converts back
        // through two's-complement negation (!r + 1).
        if r[nw - 1] & 0x8000_0000 == 0 {
            return Self::from_magnitude(BigUint::from_words(r));
        }
        let mut carry = 1u64;
        for slot in r.iter_mut() {
            let t = u64::from(!*slot) + carry;
            *slot = t as u32;
            carry = t >> 32;
        }
        // carry is zero: the magnitude of a negative nw-bit value fits.
        let mag = BigUint::from_words(r);
        Self {
            sign: if mag.is_zero() { 1 } else { -1 },
            mag,
        }
    }

    fn buf_ctz(v: &[u32]) -> usize {
        for (i, &w) in v.iter().enumerate() {
            if w != 0 {
                return i * 32 + w.trailing_zeros() as usize;
            }
        }
        0
    }

    fn buf_shr(v: &mut Vec<u32>, k: usize) {
        if k == 0 {
            return;
        }
        let total = (v.len() as u64) * 32;
        if (k as u64) >= total {
            v.clear();
            return;
        }
        let ws = k / 32;
        let bs = k % 32;
        for i in 0..v.len() - ws {
            let mut out = v[i + ws] >> bs;
            if bs != 0 && i + ws + 1 < v.len() {
                out |= v[i + ws + 1] << (32 - bs);
            }
            v[i] = out;
        }
        v.truncate(v.len() - ws);
        words::trim(v);
    }

    // Requires a >= b.
    fn buf_sub(a: &mut Vec<u32>, b: &[u32]) {
        let mut borrow: u64 = 0;
        for (i, ai) in a.iter_mut().enumerate() {
            let x = u64::from(*ai);
            let y = u64::from(if i < b.len() { b[i] } else { 0 }) + borrow;
            *ai = x.wrapping_sub(y) as u32;
            borrow = u64::from(x < y);
        }
        words::trim(a);
    }

    fn buf_shl(v: &mut Vec<u32>, k: usize) {
        if v.is_empty() || k == 0 {
            return;
        }
        let ws = k / 32;
        let bs = k % 32;
        v.splice(0..0, std::iter::repeat(0).take(ws));
        if bs != 0 {
            let mut carry: u32 = 0;
            for cur in v.iter_mut().skip(ws) {
                let c = *cur;
                *cur = (c << bs) | carry;
                carry = c >> (32 - bs);
            }
            if carry != 0 {
                v.push(carry);
            }
        }
        words::trim(v);
    }

    fn buf_to_u64(v: &[u32]) -> u64 {
        // Requires v.len() <= 2.
        let lo = u64::from(if v.is_empty() { 0 } else { v[0] });
        let hi = u64::from(if v.len() > 1 { v[1] } else { 0 });
        lo | (hi << 32)
    }

    // Both inputs are odd and nonzero.
    fn gcd_u64(mut a: u64, mut b: u64) -> u64 {
        while a != b {
            if a < b {
                std::mem::swap(&mut a, &mut b);
            }
            a -= b;
            a >>= a.trailing_zeros();
        }
        a
    }

    /// lcm = (|a| / gcd) * |b| with the division first to bound the
    /// intermediate; lcm(x, 0) == lcm(0, x) == 0. Nonnegative result.
    pub fn lcm(&self, other: &Self) -> Self {
        if self.is_zero() || other.is_zero() {
            return Self::zero();
        }
        // Release the GCD work buffer before allocating the product.
        let q = self
            .mag
            .divrem(&self.gcd(other).mag)
            .expect("gcd is nonzero")
            .0;
        Self::from_magnitude(q.mul(&other.mag))
    }
}

impl fmt::Display for BigInt {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.to_dec())
    }
}

impl FromStr for BigInt {
    type Err = ParseError;
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        Self::parse(s).ok_or(ParseError)
    }
}

impl Ord for BigInt {
    fn cmp(&self, other: &Self) -> Ordering {
        self.cmp_big(other)
    }
}

impl PartialOrd for BigInt {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

impl std::ops::Neg for BigInt {
    type Output = Self;
    fn neg(self) -> Self {
        Self::neg(&self)
    }
}

impl std::ops::Add for BigInt {
    type Output = Self;
    fn add(self, other: Self) -> Self {
        Self::add(&self, &other)
    }
}

impl std::ops::Mul for BigInt {
    type Output = Self;
    fn mul(self, other: Self) -> Self {
        Self::mul(&self, &other)
    }
}
