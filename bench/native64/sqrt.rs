        // B = 2^(64*k); high >= B^2 bounds the correction to one step.
        if self.words.len() >= 32 {
            let k = (self.words.len() - 1) / 4;
            let (low, rest) = self.words.split_at(k);
            let (mid, high) = rest.split_at(k);
            let (s, r) = Self::from_words(high.to_vec()).sqrtrem();
            let join = |upper: &Self, lower: &[u64]| {
                let mut v = Vec::with_capacity(k + upper.words.len());
                v.extend_from_slice(lower);
                v.extend_from_slice(&upper.words);
                Self::from_words(v)
            };
            let (q, u) = join(&r, mid).divrem(&s.add(&s)).expect("nonzero high root");
            let mut digits = vec![0; k];
            digits.extend_from_slice(&s.words);
            let x = Self::from_words(digits).add(&q);
            let tail = join(&u, low);
            let sq = q.square();
            if let Some(rem) = tail.sub(&sq) {
                return (x, rem);
            }
            let prev = x.sub(&Self::from_words(vec![1])).expect("positive root");
            let rem = tail.add(&x).add(&prev).sub(&sq).expect("one correction");
            return (prev, rem);
        }
