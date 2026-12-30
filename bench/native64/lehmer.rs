    /// Batched approximate-Euclid reduction of the magnitudes. Returns
    /// False when no acceptable batch step exists (the caller then takes
    /// one exact division step). Requires u >= v, v nonempty is not
    /// required here but the caller guarantees both.
    fn batch_gcd(u: &[u64], v: &[u64], first:&mut Vec<u64>, second:&mut Vec<u64>) -> bool {
        let n = u.len();
        // Batching needs aligned word counts: v is u-sized or one word
        // shorter (the caller keeps u >= v).
        if v.len() + 1 < n || n < 2 {
            return false;
        }
        // u is canonical, so its top word is nonzero: shift <= 63.
        let shift = u[n - 1].leading_zeros();
        // 64-bit window: the top word of u shifted left by `shift`, or'd
        // with the high (64 - shift) bits of the second word. A shorter
        // v contributes only the second-word part.
        let prefix = |x: &[u64]| -> u64 {
            let top = if x.len() == n { x[n - 1] } else { 0 };
            let low = if shift > 0 { x[n - 2] >> (64 - shift) } else { 0 };
            (top << shift) | low
        };
        let mut x = prefix(u);
        let mut y = prefix(v);
        // Row-major matrix (a, b; c, d), starting at the identity.
        let mut m: (i64, i64, i64, i64) = (1, 0, 0, 1);
        // Coefficient cap: bounds keep q * coeff and the running sums
        // exact in i64/i128 (the 30-bit limit of the header).
        const LIMIT: i64 = (1i64 << 30) - 1;
        let lim = i128::from(LIMIT);
        while y >= (1u64 << 33) {
            // y >= 2^33 and x < 2^64 keep q < 2^31.
            let q = (x / y) as i64;
            // Exact update in i128: |q * coeff| < 2^61 and |coeff| <=
            // 2^30, so the new row always fits i64; the cap check below
            // decides acceptance.
            let c = i128::from(m.0) - i128::from(q) * i128::from(m.2);
            let d = i128::from(m.1) - i128::from(q) * i128::from(m.3);
            if c < -lim || c > lim || d < -lim || d > lim {
                break;
            }
            m = (m.2, m.3, c as i64, d as i64);
            let r = x % y;
            x = y;
            y = r;
        }
        if m.1 == 0 {
            return false; // identity: no window step was accepted
        }
        first.resize(n,0);
        second.resize(n,0);
        let mut h: i128 = 0;
        let mut k: i128 = 0;
        for i in 0..n {
            // All signed products and sums stay below 2^96 in magnitude:
            // i128 is exact, no overflow.
            let a = i128::from(u[i]);
            let b = if i < v.len() { i128::from(v[i]) } else { 0 };
            h += a * i128::from(m.0) + b * i128::from(m.1);
            k += a * i128::from(m.2) + b * i128::from(m.3);
            let fw = h as u64;
            let sw = k as u64;
            first[i] = fw;
            second[i] = sw;
            // h - fw and k - sw are multiples of 2^64: the arithmetic
            // shift is the exact division by the radix, also for
            // negative carries.
            h = (h - i128::from(fw)) >> 64;
            k = (k - i128::from(sw)) >> 64;
        }
        if h != 0 || k != 0 {
            return false; // the update does not fit n words
        }
        words::trim(first);
        words::trim(second);
        // Accept only an exact, ordered, strictly decreasing update:
        // first >= second, first <= u, second < v. The unimodular matrix
        // then preserves the gcd exactly.
        !first.is_empty() && words::cmp(first,second)!=Ordering::Less
            && words::cmp(first,u)!=Ordering::Greater && words::cmp(second,v)==Ordering::Less
    }

    /// Lehmer-hybrid gcd: batched window steps with an exact-division
    /// fallback, finishing with the binary gcd. Nonnegative result;
    /// gcd(0, x) = |x|, gcd(0, 0) = 0.
    pub fn gcd_lehmer(&self, other: &Self) -> Self {
        let mut u = self.mag.words().to_vec();
        let mut v = other.mag.words().to_vec();
        if words::cmp(&u, &v) == Ordering::Less {
            std::mem::swap(&mut u, &mut v);
        }
        // An exact division is preferable for a very small second
        // operand: batch only while u has more than two words.
        let (mut first, mut second)=(Vec::new(),Vec::new());
        while !v.is_empty() && u.len() > 2 {
            if Self::batch_gcd(&u,&v,&mut first,&mut second) {
                std::mem::swap(&mut u,&mut first);
                std::mem::swap(&mut v,&mut second);
            } else {
                let r = words::divmod::<false>(&u, &v).1;
                u=v;
                v=r;
            }
        }
        let x = Self::from_magnitude(BigUint::from_words(u));
        if v.is_empty() {
            return x;
        }
        x.gcd_binary(&Self::from_magnitude(BigUint::from_words(v)))
    }

    pub fn gcd(&self,other:&Self) -> Self {
        if self.mag==other.mag {return Self::from_magnitude(self.mag.clone())}
        if self.mag.words().len()<4 || other.mag.words().len()<4 {
            return self.gcd_binary(other);
        }
        self.gcd_lehmer(other)
    }
