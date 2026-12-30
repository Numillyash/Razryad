//! Magnitudes in base 2^32, least significant word first.
use std::cmp::Ordering;

pub fn trim(v: &mut Vec<u32>) {
    while v.last() == Some(&0) {
        v.pop();
    }
}

pub fn cmp(a: &[u32], b: &[u32]) -> Ordering {
    a.len()
        .cmp(&b.len())
        .then_with(|| a.iter().rev().cmp(b.iter().rev()))
}

pub fn add(a: &[u32], b: &[u32]) -> Vec<u32> {
    let n = a.len().max(b.len());
    let mut out = Vec::with_capacity(n + 1);
    let mut carry = 0u64;
    for i in 0..n {
        carry += a.get(i).copied().unwrap_or(0) as u64 + b.get(i).copied().unwrap_or(0) as u64;
        out.push(carry as u32);
        carry >>= 32;
    }
    if carry != 0 {
        out.push(carry as u32);
    }
    out
}

// Requires a >= b.
pub fn sub(a: &[u32], b: &[u32]) -> Vec<u32> {
    let mut out = Vec::with_capacity(a.len());
    let mut borrow = 0;
    for (i, &x) in a.iter().enumerate() {
        let y = b.get(i).copied().unwrap_or(0) as u64 + borrow;
        out.push((x as u64).wrapping_sub(y) as u32);
        borrow = u64::from((x as u64) < y);
    }
    debug_assert_eq!(borrow, 0);
    trim(&mut out);
    out
}

fn shifted(a: &[u32], s: u32) -> Vec<u32> {
    let mut v = Vec::with_capacity(a.len() + 1);
    let mut carry = 0;
    for &x in a {
        let z = ((x as u64) << s) | carry;
        v.push(z as u32);
        carry = z >> 32;
    }
    v.push(carry as u32);
    v
}

/// Nonzero divisor. Single-word long division or normalized Knuth D.
pub fn divmod<const QUOTIENT: bool>(a: &[u32], b: &[u32]) -> (Vec<u32>, Vec<u32>) {
    debug_assert!(!b.is_empty());
    if cmp(a, b).is_lt() {
        return (vec![], a.to_vec());
    }
    let n = b.len();
    let digits = a.len() - n + 1;
    // Vec::new has no heap allocation. Digit estimates are still needed in D.
    let mut q = if QUOTIENT {
        vec![0; digits]
    } else {
        Vec::new()
    };
    if n == 1 {
        let d = b[0] as u64;
        let mut r = 0u64;
        for i in (0..a.len()).rev() {
            let z = (r << 32) | a[i] as u64;
            if QUOTIENT {
                q[i] = (z / d) as u32;
            }
            r = z % d;
        }
        trim(&mut q);
        return (q, if r == 0 { vec![] } else { vec![r as u32] });
    }

    const B: u64 = 1 << 32;
    let s = b[n - 1].leading_zeros();
    let mut u = shifted(a, s);
    let v = shifted(b, s);
    let top = v[n - 1] as u64;
    for j in (0..digits).rev() {
        let z = ((u[j + n] as u64) << 32) | u[j + n - 1] as u64;
        let mut digit = (z / top).min(B - 1);
        let mut r = z - digit * top;
        // Test the next divisor word only while the RHS fits in u64.
        while r < B && digit * v[n - 2] as u64 > (r << 32) + u[j + n - 2] as u64 {
            digit -= 1;
            r += top;
        }
        let mut borrow = 0u64;
        for i in 0..n {
            let product = digit * v[i] as u64 + borrow;
            let (lo, under) = u[j + i].overflowing_sub(product as u32);
            u[j + i] = lo;
            borrow = (product >> 32) + u64::from(under);
        }
        let (hi, under) = u[j + n].overflowing_sub(borrow as u32);
        u[j + n] = hi;
        if under {
            // The estimate can still be one too large. Restore one divisor.
            digit -= 1;
            let mut carry = 0u64;
            for i in 0..n {
                carry += u[j + i] as u64 + v[i] as u64;
                u[j + i] = carry as u32;
                carry >>= 32;
            }
            u[j + n] = u[j + n].wrapping_add(carry as u32);
        }
        debug_assert_eq!(u[j + n], 0);
        if QUOTIENT {
            q[j] = digit as u32;
        }
    }
    for i in 0..n {
        let pair = ((u[i + 1] as u64) << 32) | u[i] as u64;
        u[i] = (pair >> s) as u32;
    }
    u.truncate(n);
    trim(&mut q);
    trim(&mut u);
    (q, u)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn remainder_has_no_quotient_buffer() {
        let a = [u32::MAX; 131];
        for n in [1, 2, 65, 130, 131, 132] {
            let b = vec![0x80000001; n];
            let (q, r) = divmod::<false>(&a, &b);
            assert_eq!(q.capacity(), 0);
            assert_eq!(r, divmod::<true>(&a, &b).1);
        }
    }
}
