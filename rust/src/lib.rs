//! Razryad Core v1: standalone BigUint/BigInt, sign-magnitude.
//!
//! The word layer (words.rs) is reused exactly as provided; the magnitude
//! algorithms mirror the C++ translation of the same routines. No unsafe
//! code, no external dependencies, no RSA/FFT.

#![forbid(unsafe_code)]

mod words;

use std::cmp::Ordering;
use std::fmt;

use std::str::FromStr;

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

    /// Schoolbook multiplication over u32 words with u64 accumulators.
    pub fn mul(&self, other: &Self) -> Self {
        if self.words.is_empty() || other.words.is_empty() {
            return Self::zero();
        }
        let mut acc = vec![0u64; self.words.len() + other.words.len()];
        for (i, &x) in self.words.iter().enumerate() {
            let mut carry = 0u64;
            for (j, &y) in other.words.iter().enumerate() {
                let cur = acc[i + j] + u64::from(x) * u64::from(y) + carry;
                acc[i + j] = cur & 0xFFFF_FFFF;
                carry = cur >> 32;
            }
            let mut j = other.words.len();
            while carry != 0 {
                let cur = acc[i + j] + carry;
                acc[i + j] = cur & 0xFFFF_FFFF;
                carry = cur >> 32;
                j += 1;
            }
        }
        Self::from_words(acc.into_iter().map(|v| v as u32).collect())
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
        let bits =
            self.words.len() * 32 - self.words[self.words.len() - 1].leading_zeros() as usize;
        let shift = (bits + 1) / 2;
        let mut start = vec![0u32; shift / 32 + 1];
        start[shift / 32] = 1u32 << (shift % 32);
        let mut x = Self::from_words(start);
        let two = Self::from_words(vec![2]);
        loop {
            // Newton iteration from above: x_{k+1} = (x_k + n/x_k) / 2.
            let (q, _) = self.divrem(&x).expect("x is positive");
            let next = x.add(&q);
            let (q2, _) = next.divrem(&two).expect("two is positive");
            let candidate = q2;
            if candidate.cmp_words(&x) != Ordering::Less {
                break;
            }
            x = candidate;
        }
        // r = n - s*s (n >= s*s holds at the fixed point).
        let r = self.sub(&x.mul(&x)).expect("n >= s*s");
        (x, r)
    }

    /// n! for 0 <= n <= FACTORIAL_MAX; None beyond the bound.
    pub fn factorial(n: u32) -> Option<Self> {
        if n > FACTORIAL_MAX {
            return None;
        }
        let mut acc = Self::from_words(vec![1]);
        let mut k = 2u32;
        while k <= n {
            acc = acc.mul(&Self::from_words(vec![k]));
            k += 1;
        }
        Some(acc)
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
                base = base.mul(&base);
            }
        }
        Self {
            sign: if e & 1 == 1 { self.sign } else { 1 },
            mag: result,
        }
    }

    /// Euclidean gcd on magnitudes, dividing first each step; the result
    /// is nonnegative. gcd(0, 0) == 0.
    pub fn gcd(&self, other: &Self) -> Self {
        let mut a = self.mag.clone();
        let mut b = other.mag.clone();
        while !b.is_zero() {
            let (_, r) = words::divmod::<false>(a.words(), b.words());
            a = b;
            b = BigUint::from_words(r);
        }
        Self::from_magnitude(a)
    }

    /// lcm = (|a| / gcd) * |b| with the division first to bound the
    /// intermediate; lcm(x, 0) == lcm(0, x) == 0. Nonnegative result.
    pub fn lcm(&self, other: &Self) -> Self {
        if self.is_zero() || other.is_zero() {
            return Self::zero();
        }
        let g = self.gcd(other);
        let q = self.mag.divrem(&g.mag).expect("gcd is nonzero").0;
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
