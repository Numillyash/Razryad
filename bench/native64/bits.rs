    fn bitwise(&self, other: &Self, mode: u8) -> Self {
        let wa = self.mag.words();
        let wb = other.mag.words();
        // Both nonnegative: word operations on the zero-extended
        // magnitudes. The general path's width = max(bitlen) + 1 forces
        // a zero top bit here, so the sign buffers, the negation check
        // and the sign word drop out; from_words trims trailing zeros.
        if self.sign >= 0 && other.sign >= 0 {
            let n = wa.len().min(wb.len());
            if mode == 0 {
                let r: Vec<u64> = wa
                    .iter()
                    .zip(wb.iter())
                    .map(|(&x, &y)| x & y)
                    .collect();
                return Self::from_magnitude(BigUint::from_words(r));
            }
            let mut r: Vec<u64> =
                if wa.len() >= wb.len() { wa.to_vec() } else { wb.to_vec() };
            for i in 0..n {
                r[i] = if mode == 1 { wa[i] | wb[i] } else { wa[i] ^ wb[i] };
            }
            return Self::from_magnitude(BigUint::from_words(r));
        }
        let la = Self::bit_length(&self.mag);
        let lb = Self::bit_length(&other.mag);
        let width = la.max(lb) + 1;
        let nw = (width + 63) / 64;
        // -A = !(A-1); only the first nonzero limb needs the borrow.
        // Fold both arguments into one buffer using the operation's identity.
        let mut r = vec![if mode == 0 { u64::MAX } else { 0 }; nw];
        fn fold(r: &mut [u64], m: &[u64], neg: bool, op: impl Fn(u64, u64) -> u64) {
            let first = if neg { m.iter().position(|&w| w != 0) } else { None };
            if let Some(j) = first {
                for x in &mut r[..j] {
                    *x = op(*x, 0);
                }
                r[j] = op(r[j], !(m[j] - 1));
                for (x, &y) in r[j+1..].iter_mut().zip(&m[j+1..]) {
                    *x = op(*x, !y);
                }
            } else {
                for (x, &y) in r.iter_mut().zip(m) {
                    *x = op(*x, y);
                }
            }
            let pad = if first.is_some() { u64::MAX } else { 0 };
            for x in &mut r[m.len()..] {
                *x = op(*x, pad);
            }
        }
        for (m, neg) in [(wa, self.sign < 0), (wb, other.sign < 0)] {
            match mode {
                0 => fold(&mut r, m, neg, |x, y| x & y),
                1 => fold(&mut r, m, neg, |x, y| x | y),
                _ => fold(&mut r, m, neg, |x, y| x ^ y),
            }
        }
        // The top bit decides the sign; a negative result converts back
        // through two's-complement negation (!r + 1).
        if r[nw - 1] & 0x8000_0000_0000_0000 == 0 {
            return Self::from_magnitude(BigUint::from_words(r));
        }
        let mut carry = 1u128;
        for slot in r.iter_mut() {
            let t = u128::from(!*slot) + carry;
            *slot = t as u64;
            carry = t >> 64;
        }
        // carry is zero: the magnitude of a negative nw-bit value fits.
        let mag = BigUint::from_words(r);
        Self {
            sign: if mag.is_zero() { 1 } else { -1 },
            mag,
        }
    }
