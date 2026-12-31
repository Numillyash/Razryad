//! Unsigned little-endian limbs. All output storage belongs to the caller.
#[derive(Clone, Copy)]
pub enum Logic {
    And,
    Or,
    Xor,
}

macro_rules! buffers {
    ($module:ident, $word:ty, $double:ty) => {
        pub mod $module {
            use super::Logic;
            use crate::{Error, Status};
            use core::cmp::Ordering;
            type W = $word;
            type D = $double;
            const BITS: usize = W::BITS as usize;

            fn check(n: usize, m: usize, cap: usize) -> Status {
                if n == 0 || n != m || cap < n {
                    Err(Error::Capacity)
                } else {
                    Ok(())
                }
            }
            pub fn compare(a: &[W], b: &[W]) -> Result<Ordering, Error> {
                check(a.len(), b.len(), a.len())?;
                Ok(a.iter().rev().cmp(b.iter().rev()))
            }
            pub fn add_into(a: &[W], b: &[W], z: &mut [W]) -> Status {
                check(a.len(), b.len(), z.len().saturating_sub(1))?;
                let mut carry = 0;
                for i in 0..a.len() {
                    let t = a[i] as D + b[i] as D + carry;
                    z[i] = t as W;
                    carry = t >> BITS;
                }
                z[a.len()] = carry as W;
                Ok(())
            }
            fn subtract(z: &mut [W], b: &[W]) {
                let mut borrow = 0;
                for (x, &y) in z.iter_mut().zip(b) {
                    let v = y as D + borrow;
                    borrow = ((*x as D) < v) as D;
                    *x = x.wrapping_sub(v as W);
                }
            }
            pub fn sub_into(a: &[W], b: &[W], z: &mut [W]) -> Status {
                check(a.len(), b.len(), z.len())?;
                if compare(a, b)?.is_lt() {
                    return Err(Error::Domain);
                }
                z[..a.len()].copy_from_slice(a);
                subtract(z, b);
                Ok(())
            }
            pub fn logic_into(a: &[W], b: &[W], op: Logic, z: &mut [W]) -> Status {
                check(a.len(), b.len(), z.len())?;
                for i in 0..a.len() {
                    z[i] = match op {
                        Logic::And => a[i] & b[i],
                        Logic::Or => a[i] | b[i],
                        Logic::Xor => a[i] ^ b[i],
                    };
                }
                Ok(())
            }
            pub fn not_into(a: &[W], z: &mut [W]) -> Status {
                check(a.len(), a.len(), z.len())?;
                for (x, &v) in z.iter_mut().zip(a) {
                    *x = !v;
                }
                Ok(())
            }
            /// Logical shift, discarding bits outside the original width.
            pub fn shift_into(a: &[W], k: usize, left: bool, z: &mut [W]) -> Status {
                let n = a.len();
                check(n, n, z.len())?;
                let (d, s) = (k / BITS, k % BITS);
                for i in 0..n {
                    z[i] = if left && i >= d {
                        let j = i - d;
                        (a[j] << s)
                            | if s > 0 && j > 0 {
                                a[j - 1] >> (BITS - s)
                            } else {
                                0
                            }
                    } else if !left && d < n - i {
                        let j = i + d;
                        (a[j] >> s)
                            | if s > 0 && j + 1 < n {
                                a[j + 1] << (BITS - s)
                            } else {
                                0
                            }
                    } else {
                        0
                    };
                }
                Ok(())
            }
            pub fn mul_into(a: &[W], b: &[W], z: &mut [W]) -> Status {
                if a.is_empty() || b.is_empty() || z.len() < a.len() + b.len() {
                    return Err(Error::Capacity);
                }
                z[..a.len() + b.len()].fill(0);
                for (i, &x) in a.iter().enumerate() {
                    let mut carry = 0;
                    for (j, &y) in b.iter().enumerate() {
                        let t = (x as D) * (y as D) + z[i + j] as D + carry;
                        z[i + j] = t as W;
                        carry = t >> BITS;
                    }
                    z[i + b.len()] = carry as W;
                }
                Ok(())
            }
            pub fn divrem_into(a: &[W], b: &[W], q: &mut [W], r: &mut [W]) -> Status {
                check(a.len(), a.len(), q.len())?;
                check(b.len(), b.len(), r.len())?;
                let n = b
                    .iter()
                    .rposition(|&x| x != 0)
                    .ok_or(Error::DivisionByZero)?
                    + 1;
                r[..b.len()].fill(0);
                let r = &mut r[..n];
                for i in (0..a.len()).rev() {
                    q[i] = 0;
                    for k in (0..BITS).rev() {
                        let mut carry = (a[i] >> k) & 1;
                        for x in r.iter_mut() {
                            let next = *x >> (BITS - 1);
                            *x = (*x << 1) | carry;
                            carry = next;
                        }
                        if carry != 0 || r.iter().rev().cmp(b[..n].iter().rev()).is_ge() {
                            subtract(r, &b[..n]);
                            q[i] |= 1 << k;
                        }
                    }
                }
                Ok(())
            }
            /// Size in words for any extended operation, excluding outputs.
            pub fn math_words(n: usize) -> Option<usize> {
                if n == 0 || n > usize::MAX / (4 * core::mem::size_of::<W>()) {
                    None
                } else {
                    Some(4 * n)
                }
            }
            fn workspace(n: usize, work: &mut [W]) -> Result<&mut [W], Error> {
                work.get_mut(..math_words(n).ok_or(Error::Capacity)?)
                    .ok_or(Error::Capacity)
            }
            fn times(x: &mut [W], y: Option<&[W]>, tmp: &mut [W]) -> Status {
                let n = x.len();
                mul_into(x, y.unwrap_or(x), tmp)?;
                if tmp[n..2 * n].iter().any(|&v| v != 0) {
                    return Err(Error::Capacity);
                }
                x.copy_from_slice(&tmp[..n]);
                Ok(())
            }
            fn power(a: &[W], e: u16, x: &mut [W], tmp: &mut [W]) -> Status {
                if e == 0 {
                    x.fill(0);
                    x[0] = 1;
                    return Ok(());
                }
                x.copy_from_slice(a);
                for i in (0..15 - e.leading_zeros()).rev() {
                    times(x, None, tmp)?;
                    if e & (1 << i) != 0 {
                        times(x, Some(a), tmp)?;
                    }
                }
                Ok(())
            }
            fn euclid(a: &[W], b: &[W], work: &mut [W]) -> Status {
                let n = a.len();
                let (x, rest) = work.split_at_mut(n);
                let (y, rest) = rest.split_at_mut(n);
                let (q, r) = rest.split_at_mut(n);
                x.copy_from_slice(a);
                y.copy_from_slice(b);
                while y.iter().any(|&v| v != 0) {
                    divrem_into(x, y, q, r)?;
                    x.copy_from_slice(y);
                    y.copy_from_slice(r);
                }
                Ok(())
            }
            pub fn gcd_into(a: &[W], b: &[W], z: &mut [W], work: &mut [W]) -> Status {
                let n = a.len();
                check(n, b.len(), z.len())?;
                let w = workspace(n, work)?;
                euclid(a, b, w)?;
                z[..n].copy_from_slice(&w[..n]);
                Ok(())
            }
            pub fn lcm_into(a: &[W], b: &[W], z: &mut [W], work: &mut [W]) -> Status {
                let n = a.len();
                check(n, b.len(), z.len())?;
                let w = workspace(n, work)?;
                if a.iter().all(|&x| x == 0) || b.iter().all(|&x| x == 0) {
                    z[..n].fill(0);
                    return Ok(());
                }
                euclid(a, b, w)?;
                let (g, rest) = w.split_at_mut(n);
                let (q, tmp) = rest.split_at_mut(n);
                divrem_into(a, g, q, &mut tmp[..n])?;
                times(q, Some(b), tmp)?;
                z[..n].copy_from_slice(q);
                Ok(())
            }
            pub fn pow_into(a: &[W], e: u16, z: &mut [W], work: &mut [W]) -> Status {
                let n = a.len();
                check(n, n, z.len())?;
                let (x, tmp) = workspace(n, work)?.split_at_mut(n);
                power(a, e, x, tmp)?;
                z[..n].copy_from_slice(x);
                Ok(())
            }
            pub fn factorial_into(k: u16, z: &mut [W], work: &mut [W]) -> Status {
                let n = z.len();
                let (x, rest) = workspace(n, work)?.split_at_mut(n);
                let (factor, tmp) = rest.split_at_mut(n);
                x.fill(0);
                x[0] = 1;
                for i in 2..=k {
                    let mut v = i as u32;
                    for word in &mut *factor {
                        *word = v as W;
                        v = v.checked_shr(W::BITS).unwrap_or(0);
                    }
                    if v != 0 {
                        return Err(Error::Capacity);
                    }
                    times(x, Some(factor), tmp)?;
                }
                z.copy_from_slice(x);
                Ok(())
            }
            pub fn rootrem_into(
                a: &[W],
                degree: u16,
                z: &mut [W],
                rem: &mut [W],
                work: &mut [W],
            ) -> Status {
                if degree == 0 {
                    return Err(Error::Domain);
                }
                let n = a.len();
                check(n, n, z.len().min(rem.len()))?;
                let bits = n.checked_mul(BITS).ok_or(Error::Capacity)?;
                let (x, rest) = workspace(n, work)?.split_at_mut(n);
                let (p, tmp) = rest.split_at_mut(n);
                x.fill(0);
                for i in (0..=(bits - 1) / degree as usize).rev() {
                    let mask = 1 << (i % BITS);
                    x[i / BITS] |= mask;
                    if power(x, degree, p, tmp).is_err() || compare(p, a)?.is_gt() {
                        x[i / BITS] ^= mask;
                    }
                }
                power(x, degree, p, tmp)?;
                sub_into(a, p, rem)?;
                z[..n].copy_from_slice(x);
                Ok(())
            }
        }
    };
}
buffers!(w8, u8, u16);
buffers!(w16, u16, u32);
buffers!(w32, u32, u64);
