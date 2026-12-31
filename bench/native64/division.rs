// b == 2^pos, or None. pos = ws*64 + bs with 0 <= bs < 64.
fn power_two_split(b: &[u64]) -> Option<(usize, u32)> {
    let n = b.len();
    let top = *b.last()?;
    if !top.is_power_of_two() {
        return None;
    }
    if b[..n - 1].iter().any(|&w| w != 0) {
        return None;
    }
    Some((n - 1, top.trailing_zeros()))
}

// Quotient a >> pos and remainder a & (2^pos - 1) by word shifts.
fn divmod_pow2<const QUOTIENT: bool>(a: &[u64], ws: usize, bs: u32) -> (Vec<u64>, Vec<u64>) {
    let m = a.len();
    // Remainder: the ws full low words plus the partial word at ws.
    let mut r: Vec<u64> = if ws == 0 {
        Vec::new()
    } else {
        a[..ws].to_vec()
    };
    if bs != 0 && ws < m {
        // bs is 1..=63 here, so the shift never hits 64.
        r.push(a[ws] & ((1u64 << bs) - 1));
    }
    trim(&mut r);
    let mut q: Vec<u64> = Vec::new();
    if QUOTIENT {
        q.reserve(m.saturating_sub(ws));
        for i in ws..m {
            let lo = a[i] >> bs; // bs is 0..=63; >> 0 is the identity
            let hi = if bs != 0 && i + 1 < m {
                a[i + 1] << (64 - bs) // bs != 0, so 64-bs is 1..=63
            } else {
                0
            };
            q.push(lo | hi);
        }
        trim(&mut q);
    }
    (q, r)
}

/// Nonzero canonical divisor. Single-word long division, fast paths, or
/// normalized Knuth D. Returns (q, r) with r canonical; for
/// QUOTIENT=false, q is the empty zero-capacity buffer and the digit
/// estimates are still computed (they drive the multiply-subtract).
pub fn divmod<const QUOTIENT: bool>(a: &[u64], b: &[u64]) -> (Vec<u64>, Vec<u64>) {
    debug_assert!(!b.is_empty());
    if cmp(a, b).is_lt() {
        return (Vec::new(), a.to_vec());
    }
    let n = b.len();

    // Fast path: power-of-two divisor.
    if let Some((ws, bs)) = power_two_split(b) {
        return divmod_pow2::<QUOTIENT>(a, ws, bs);
    }

    // Fast path: equal lengths, identical leading bit, a >= b (checked
    // above). Then a < 2b, so the quotient is exactly 1.
    if a.len() == n && a[n - 1].leading_zeros() == b[n - 1].leading_zeros() {
        let q: Vec<u64> = if QUOTIENT { vec![1] } else { Vec::new() };
        return (q, sub(a, b));
    }

    let digits = a.len() - n + 1;
    let mut q: Vec<u64> = Vec::new();
    if QUOTIENT {
        q.resize(digits, 0);
    }
    if n == 1 {
        let d = b[0] as u128;
        let mut r = 0u128;
        for i in (0..a.len()).rev() {
            let z = (r << 64) | a[i] as u128;
            if QUOTIENT {
                q[i] = (z / d) as u64;
            }
            r = z % d;
        }
        if QUOTIENT {
            trim(&mut q);
        }
        return (q, if r == 0 { Vec::new() } else { vec![r as u64] });
    }

    let s = b[n - 1].leading_zeros();
    // Normalize once; s == 0 borrows b and appends only the carry word.
    let mut ua: Vec<u64>;
    let vb: Vec<u64>;
    let v: &[u64];
    if s == 0 {
        ua = Vec::with_capacity(a.len() + 1);
        ua.extend_from_slice(a);
        ua.push(0); // Knuth window headroom; never written except by D.
        v = b;
    } else {
        ua = shifted(a, s);
        vb = shifted(b, s);
        v = &vb;
    }
    let top = v[n - 1];
    let top128 = top as u128;
    let v2 = v[n - 2] as u128;

    for j in (0..digits).rev() {
        // Knuth D3 estimate with the exact high-word bound digit <= B-1:
        // high < top gives a representable quotient directly; high >= top
        // clamps to B-1 and the remainder low+top may go wide.
        let high = ua[j + n];
        let low = ua[j + n - 1];
        let mut digit: u64;
        let mut rem: u64;
        let mut wide: bool;
        if high < top {
            let z = ((high as u128) << 64) | low as u128;
            digit = (z / top128) as u64; // z < top * 2^64, so it fits
            rem = (z - (digit as u128) * top128) as u64; // < top < 2^64
            wide = false;
        } else {
            digit = u64::MAX;
            let sum = (low as u128) + top128;
            rem = sum as u64;
            wide = (sum >> 64) != 0; // wrapped: rem < low
        }
        // Correction loop: at most two decrements (Knuth 4.3.1).
        while !wide && (digit as u128) * v2 > (((rem as u128) << 64) | ua[j + n - 2] as u128) {
            digit -= 1; // digit > 0: the test would fail at 0
            let nr = (rem as u128) + top128;
            wide = (nr >> 64) != 0;
            rem = nr as u64;
        }
        // Multiply-subtract ua[j..j+n] -= digit*v[0..n-1] with a 64-bit
        // borrow. product = digit*v[i] + borrow < 2^128 keeps every
        // intermediate inside the provably exact wrapping steps below.
        let mut borrow: u64 = 0;
        for i in 0..n {
            let prod = (digit as u128) * (v[i] as u128);
            let plo = prod as u64;
            let phi = (prod >> 64) as u64; // <= 2^64-2, so phi+1 never wraps
            let x = ua[j + i];
            let sum = plo.wrapping_add(borrow);
            let c = u64::from(sum < plo);
            let hi = phi.wrapping_add(c);
            let d = x.wrapping_sub(sum);
            let under = u64::from(x < sum);
            ua[j + i] = d;
            borrow = hi.wrapping_add(under); // <= 2^64-1, exact
        }
        let xtop = ua[j + n];
        let dtop = xtop.wrapping_sub(borrow);
        let under_top = xtop < borrow;
        ua[j + n] = dtop;
        if under_top {
            // The estimate can still be one too large: restore one
            // divisor with a 64-bit carry add. The carry out of the top
            // word cancels the borrow and is discarded, exactly as in
            // the validated C++ baseline.
            digit -= 1;
            let mut carry: u64 = 0;
            for i in 0..n {
                let x2 = ua[j + i];
                let sum2 = x2.wrapping_add(v[i]);
                let c2a = u64::from(sum2 < x2);
                let sum3 = sum2.wrapping_add(carry);
                let c2b = u64::from(sum3 < sum2);
                ua[j + i] = sum3;
                carry = c2a + c2b; // <= 2, exact
            }
            ua[j + n] = ua[j + n].wrapping_add(carry);
        }
        debug_assert_eq!(ua[j + n], 0);
        if QUOTIENT {
            q[j] = digit;
        }
    }
    // Unnormalize the remainder; the shift is the identity when s == 0
    // and is skipped entirely there (no shift by 64: s is 1..=63).
    if s != 0 {
        for i in 0..n {
            let pair = ((ua[i + 1] as u128) << 64) | ua[i] as u128;
            ua[i] = (pair >> s) as u64;
        }
    }
    ua.truncate(n);
    if QUOTIENT {
        trim(&mut q);
    }
    trim(&mut ua);
    (q, ua) // the normalized working copy is reused as the remainder
}

#[cfg(test)]
mod fast_tests {
    use super::*;
    #[test]
    fn powers_of_two() {
        for p in 0..=127 {
            let value = 1u128 << p;
            let mut divisor = vec![value as u64, (value >> 64) as u64];
            trim(&mut divisor);
            for x in [0u128, 1, value - 1, value, value + 1, u128::MAX] {
                let mut a = vec![x as u64, (x >> 64) as u64];
                trim(&mut a);
                let (q, r) = divmod::<true>(&a, &divisor);
                let (empty, r2) = divmod::<false>(&a, &divisor);
                let int = |v: &[u64]| {
                    v.iter()
                        .rev()
                        .fold(0u128, |acc, &w| (acc << 64) | w as u128)
                };
                assert_eq!((int(&q), int(&r)), (x / value, x % value));
                assert_eq!(r, r2);
                assert_eq!(empty.capacity(), 0);
            }
        }
    }

    #[test]
    fn same_length() {
        let a = [0, 0, 9];
        let b = [1, 0, 8];
        assert_eq!(divmod::<true>(&a, &b), (vec![1], vec![u64::MAX, u64::MAX]));
    }
}
