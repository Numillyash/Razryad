        // Experimental 2n/n only. B = 2^(64*h), n = 2h, other >= B^2/2.
        let n = other.words.len();
        if n > 128 && n % 2 == 0 && other.words[n-1] >> 63 != 0
            && self.words.len() > n && self.words.len() - n > n/2 && self.words.len() - n <= n
            // The baseline skips the zero digits of a shifted divisor.
            && self.words[n..] != other.words[..]
        {
            let h = n / 2;
            let split = |x: &Self, k: usize| {
                let (lo, hi) = x.words.split_at(k.min(x.words.len()));
                (Self::from_words(hi.to_vec()), Self::from_words(lo.to_vec()))
            };
            let join = |hi: &Self, lo: &Self| {
                let mut v = lo.words.clone();
                v.resize(h, 0);
                v.extend_from_slice(&hi.words);
                Self::from_words(v)
            };
            let (bh, bl) = split(other, h);
            let one = Self::from_words(vec![1]);
            // Divide u*B + l by other, given u < other and l < B.
            let step = |u: &Self, l: &Self| -> Option<(Self, Self)> {
                let (mut q, mut r) = u.divrem(&bh)?;
                if q.words.len() > h {
                    q = Self::from_words(vec![u64::MAX; h]);
                    r = u.sub(&q.mul(&bh))?;
                }
                let mut tail = join(&r, l);
                let product = q.mul(&bl);
                while tail < product {
                    q = q.sub(&one)?;
                    tail = tail.add(other);
                }
                Some((q, tail.sub(&product)?))
            };
            let (mut u, low) = split(self, n);
            let (mid, last) = split(&low, h);
            let carry = &u >= other;
            if carry { u = u.sub(other)?; }
            let (mut qh, r) = step(&u, &mid)?;
            let (ql, rem) = step(&r, &last)?;
            if carry {
                qh.words.resize(h + 1, 0);
                qh.words[h] = 1;
            }
            return Some((join(&qh, &ql), rem));
        }
