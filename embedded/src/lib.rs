//! Signed, fixed-capacity W16 arithmetic for caller-owned storage.
#![no_std]
#![forbid(unsafe_code)]
use core::cmp::Ordering;
mod ops;
pub mod words;

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    Capacity,
    DivisionByZero,
    Domain,
}
type Status = Result<(), Error>;

#[repr(C)]
pub struct Fixed<const N: usize> {
    words: [u16; N],
    negative: bool,
}

impl<const N: usize> Fixed<N> {
    pub const fn zero() -> Self {
        assert!(N > 0 && N <= 256);
        Self {
            words: [0; N],
            negative: false,
        }
    }
    pub fn words(&self) -> &[u16; N] {
        &self.words
    }
    pub fn negative(&self) -> bool {
        self.negative
    }
    fn empty(&self) -> bool {
        self.words.iter().all(|&x| x == 0)
    }
    pub fn load(&mut self, words: &[u16], negative: bool) -> Status {
        if words.len() > N {
            return Err(Error::Capacity);
        }
        self.words[..words.len()].copy_from_slice(words);
        self.words[words.len()..].fill(0);
        self.negative = negative && !self.empty();
        Ok(())
    }
    fn magnitude_cmp(&self, b: &Self) -> Ordering {
        self.words.iter().rev().cmp(b.words.iter().rev())
    }
    pub fn compare(&self, b: &Self) -> Ordering {
        match (self.negative, b.negative) {
            (true, true) => b.magnitude_cmp(self),
            (false, false) => self.magnitude_cmp(b),
            _ => b.negative.cmp(&self.negative),
        }
    }
    // Compute |self|-|b| modulo 2^(16N); caller knows the order.
    fn subtract(&mut self, b: &Self) {
        let mut borrow = 0;
        for i in 0..N {
            let d = self.words[i] as i32 - b.words[i] as i32 - borrow;
            self.words[i] = d as u16;
            borrow = (d < 0) as i32;
        }
    }
    fn sum(&self, b: &Self, neg: bool, out: &mut Self) -> Status {
        if self.negative == neg {
            // Validate before writing: no partial result on overflow.
            let mut carry = 0;
            for i in 0..N {
                carry = (self.words[i] as u32 + b.words[i] as u32 + carry) >> 16;
            }
            if carry != 0 {
                return Err(Error::Capacity);
            }
            for i in 0..N {
                let t = self.words[i] as u32 + b.words[i] as u32 + carry;
                out.words[i] = t as u16;
                carry = t >> 16;
            }
            out.negative = self.negative && !out.empty();
        } else {
            let (hi, lo, sign) = if self.magnitude_cmp(b) == Ordering::Less {
                (b, self, neg)
            } else {
                (self, b, self.negative)
            };
            out.words.copy_from_slice(&hi.words);
            out.subtract(lo);
            out.negative = sign && !out.empty();
        }
        Ok(())
    }
    pub fn add(&self, b: &Self, out: &mut Self) -> Status {
        self.sum(b, b.negative, out)
    }
    pub fn sub(&self, b: &Self, out: &mut Self) -> Status {
        self.sum(b, !b.negative, out)
    }
    /// Scratch is clobbered even on overflow. The result remains unchanged on error.
    pub fn mul(&self, b: &Self, out: &mut Self, scratch: &mut Self) -> Status {
        scratch.words.fill(0);
        scratch.negative = false;
        let used = b.words.iter().rposition(|&x| x != 0).map_or(0, |i| i + 1);
        for i in 0..N {
            let x = self.words[i] as u32;
            if x == 0 {
                continue;
            }
            if used > N - i {
                return Err(Error::Capacity);
            }
            let mut carry = 0;
            for j in 0..used {
                let t = x * b.words[j] as u32 + scratch.words[i + j] as u32 + carry;
                scratch.words[i + j] = t as u16;
                carry = t >> 16;
            }
            if carry != 0 {
                if i + used == N {
                    return Err(Error::Capacity);
                }
                scratch.words[i + used] = carry as u16;
            }
        }
        out.words.copy_from_slice(&scratch.words);
        out.negative = self.negative != b.negative && !out.empty();
        Ok(())
    }
    /// Euclidean division. For nonzero b the two results always fit.
    pub fn divrem(&self, b: &Self, q: &mut Self, r: &mut Self) -> Status {
        if b.empty() {
            return Err(Error::DivisionByZero);
        }
        q.words.fill(0);
        r.words.fill(0);
        r.negative = false;
        for bit in (0..16 * N).rev() {
            // Shift in one dividend bit. The prefix never exceeds the dividend.
            let mut carry = (self.words[bit / 16] >> (bit % 16)) & 1;
            for w in &mut r.words {
                let next = *w >> 15;
                *w = (*w << 1) | carry;
                carry = next;
            }
            if r.magnitude_cmp(b) != Ordering::Less {
                r.subtract(b);
                q.words[bit / 16] |= 1 << (bit % 16);
            }
        }
        if self.negative && !r.empty() {
            let mut borrow = 0;
            for i in 0..N {
                let d = b.words[i] as i32 - r.words[i] as i32 - borrow;
                r.words[i] = d as u16;
                borrow = (d < 0) as i32;
            }
            for w in &mut q.words {
                let (v, overflow) = w.overflowing_add(1);
                *w = v;
                if !overflow {
                    break;
                }
            }
        }
        q.negative = self.negative != b.negative && !q.empty();
        Ok(())
    }
}
