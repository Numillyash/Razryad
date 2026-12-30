//! Experimental full products of equal-length magnitudes; no padding or allocation.
pub(crate) fn work(mut n: usize, leaf: usize) -> usize {
    let mut words = 0;
    while n > leaf && n % 2 == 0 && n > 1 {
        words += n;
        n /= 2;
    }
    words
}

macro_rules! kernel {
    ($name:ident, $word:ty, $wide:ty) => {
        pub(crate) mod $name {
            type W = $word;
            type D = $wide;
            const BITS: u32 = W::BITS;

            fn difference(x: &[W], y: &[W], d: &mut [W]) -> bool {
                let negative = x.iter().rev().cmp(y.iter().rev()).is_lt();
                let (x, y) = if negative { (y, x) } else { (x, y) };
                let mut borrow = 0;
                for ((slot, &a), &b) in d.iter_mut().zip(x).zip(y) {
                    let sub = D::from(b) + borrow;
                    *slot = D::from(a).wrapping_sub(sub) as W;
                    borrow = D::from(D::from(a) < sub);
                }
                negative
            }

            pub fn multi(a: &[W], b: &[W], out: &mut [W], scratch: &mut [W], leaf: usize) {
                let n = a.len();
                debug_assert!(leaf > 0 && b.len() == n && out.len() == 2 * n);
                if n <= leaf || n % 2 != 0 {
                    out.fill(0);
                    for (i, &x) in a.iter().enumerate() {
                        let mut carry = 0;
                        for (slot, &y) in out[i..i + n].iter_mut().zip(b) {
                            let t = D::from(x) * D::from(y) + D::from(*slot) + carry;
                            *slot = t as W;
                            carry = t >> BITS;
                        }
                        out[i + n] = carry as W;
                    }
                    return;
                }
                let h = n / 2;
                let (al, ah) = a.split_at(h);
                let (bl, bh) = b.split_at(h);
                let (mid, tail) = scratch.split_at_mut(n);
                let (lo, hi) = out.split_at_mut(n);
                // The output is still free for the two half differences.
                let (da, db) = lo.split_at_mut(h);
                let neg = difference(ah, al, da) ^ difference(bl, bh, db);
                multi(da, db, mid, tail, leaf);
                multi(al, bl, lo, tail, leaf);
                multi(ah, bh, hi, tail, leaf);

                // z1 = lo + hi + signed difference product.
                let mask = if neg { W::MAX } else { 0 };
                let mut carry = D::from(neg);
                for ((m, &x), &y) in mid.iter_mut().zip(lo.iter()).zip(hi.iter()) {
                    let t = D::from(x) + D::from(y) + D::from(*m ^ mask) + carry;
                    *m = t as W;
                    carry = t >> BITS;
                }
                let top = carry - D::from(neg);
                carry = 0;
                for (d, &m) in out[h..h + n].iter_mut().zip(mid.iter()) {
                    let t = D::from(*d) + D::from(m) + carry;
                    *d = t as W;
                    carry = t >> BITS;
                }
                carry += top;
                for d in &mut out[h + n..] {
                    if carry == 0 {
                        break;
                    }
                    let t = D::from(*d) + carry;
                    *d = t as W;
                    carry = t >> BITS;
                }
                debug_assert_eq!(carry, 0);
            }
        }
    };
}
kernel!(w32, u32, u64);
kernel!(w64, u64, u128);

use crate::BigUint;

/// Experimental equal-length product. None for unsupported lengths or zero leaf.
pub fn mul32(x: &BigUint, y: &BigUint, leaf: usize) -> Option<BigUint> {
    let (a, b) = (x.words(), y.words());
    let n = a.len();
    if leaf == 0 || n == 0 || n != b.len() || n > 512 {
        return None;
    }
    let mut v = vec![0; 2 * n];
    w32::multi(a, b, &mut v, &mut vec![0; work(n, leaf)], leaf);
    Some(BigUint::from_words(v))
}

/// Pack pairs of W32 limbs temporarily. Only even W32 lengths are accepted.
pub fn mul64(x: &BigUint, y: &BigUint, leaf: usize) -> Option<BigUint> {
    let (a, b) = (x.words(), y.words());
    let n = a.len();
    if leaf == 0 || n == 0 || n % 2 != 0 || n != b.len() || n > 512 {
        return None;
    }
    fn pack(v: &[u32]) -> Vec<u64> {
        v.chunks_exact(2)
            .map(|p| u64::from(p[0]) | (u64::from(p[1]) << 32))
            .collect()
    }
    let mut v = vec![0; n];
    w64::multi(
        &pack(a),
        &pack(b),
        &mut v,
        &mut vec![0; work(n / 2, leaf)],
        leaf,
    );
    Some(BigUint::from_words(
        v.into_iter()
            .flat_map(|x| [x as u32, (x >> 32) as u32])
            .collect(),
    ))
}
