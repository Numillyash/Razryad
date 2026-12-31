pub fn add(a: &[u64], b: &[u64]) -> Vec<u64> {
    let na = a.len();
    let nb = b.len();
    let lo = na.min(nb); // common words
    let hi = na.max(nb); // longer operand
    let mut out = Vec::with_capacity(hi + 1);
    let mut carry = 0u128;
    for i in 0..lo {
        carry += a[i] as u128 + b[i] as u128;
        out.push(carry as u64);
        carry >>= 64;
    }
    let tail = if na >= nb { &a[lo..] } else { &b[lo..] };
    for &x in tail {
        carry += x as u128;
        out.push(carry as u64);
        carry >>= 64;
    }
    if carry != 0 {
        out.push(carry as u64);
    }
    out
}

// Requires a >= b.
pub fn sub(a: &[u64], b: &[u64]) -> Vec<u64> {
    let mut out = Vec::with_capacity(a.len());
    let mut borrow = 0u128;
    let nb = a.len().min(b.len());
    for i in 0..nb {
        let y = b[i] as u128 + borrow;
        out.push((a[i] as u128).wrapping_sub(y) as u64);
        borrow = u128::from((a[i] as u128) < y);
    }
    // Tail: only the minuend and any pending borrow (plain 64-bit).
    let mut bo = borrow as u64;
    for &x in &a[nb..] {
        let d = x.wrapping_sub(bo);
        bo = u64::from(x < bo);
        out.push(d);
    }
    debug_assert_eq!(bo, 0);
    trim(&mut out);
    out
}
