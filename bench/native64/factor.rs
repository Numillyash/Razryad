    /// n! for 0 <= n <= FACTORIAL_MAX; None beyond the bound.
    pub fn factorial(n: u32) -> Option<Self> {
        if n > FACTORIAL_MAX {
            return None;
        }
        if n <= 20 {
            return Some(Self::from_words(vec![(2..=u64::from(n)).product()]));
        }
        fn product(words: &[u64]) -> BigUint {
            if words.len() == 1 {
                return BigUint::from_words(vec![words[0]]);
            }
            let (lo, hi) = words.split_at(words.len() / 2);
            product(lo).mul(&product(hi))
        }
        // Keep only packed odd factors until the final exact shift.
        let mut leaves = Vec::with_capacity(n as usize / 5 + 1);
        let mut shift = 0usize;
        let mut v = 1u64;
        for i in 2..=n {
            let zeros = i.trailing_zeros();
            shift += zeros as usize;
            let odd = u64::from(i >> zeros);
            if let Some(next) = v.checked_mul(odd) {
                v = next;
            } else {
                leaves.push(v);
                v = odd;
            }
        }
        leaves.push(v);
        let mut acc = product(&leaves);
        BigInt::buf_shl(&mut acc.words, shift);
        Some(acc)
    }
