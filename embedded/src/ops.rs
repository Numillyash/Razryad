use super::{Error, Fixed, Ordering, Status};

impl<const N: usize> Fixed<N> {
    fn copy(&mut self, x: &Self) {
        self.words.copy_from_slice(&x.words);
        self.negative = x.negative;
    }
    fn length(&self) -> usize {
        self.words
            .iter()
            .rposition(|&x| x != 0)
            .map_or(0, |i| 16 * (i + 1) - self.words[i].leading_zeros() as usize)
    }
    fn left(&mut self) {
        let mut c = 0;
        for w in &mut self.words {
            let x = *w;
            *w = (x << 1) | c;
            c = x >> 15;
        }
    }
    fn right(&mut self) {
        let mut c = 0;
        for w in self.words.iter_mut().rev() {
            let x = *w;
            *w = (x >> 1) | c;
            c = x << 15;
        }
    }
    pub fn shl(&self, k: usize, out: &mut Self) -> Status {
        if !self.empty() && k > 16 * N - self.length() {
            return Err(Error::Capacity);
        }
        out.copy(self);
        if !self.empty() {
            for _ in 0..k {
                out.left();
            }
        }
        Ok(())
    }
    pub fn shr(&self, k: usize, out: &mut Self) {
        out.copy(self);
        let mut lost = false;
        for _ in 0..k.min(16 * N) {
            lost |= out.words[0] & 1 != 0;
            out.right();
        }
        if self.negative && lost {
            for w in &mut out.words {
                *w = w.wrapping_add(1);
                if *w != 0 {
                    break;
                }
            }
        }
    }
    fn tc(x: u16, neg: bool, c: &mut bool) -> u16 {
        if !neg {
            return x;
        }
        let (v, carry) = (!x).overflowing_add(*c as u16);
        *c = carry;
        v
    }
    fn bits(&self, b: &Self, out: &mut Self, op: impl Fn(u16, u16) -> u16) -> Status {
        let sign = op(
            if self.negative { u16::MAX } else { 0 },
            if b.negative { u16::MAX } else { 0 },
        ) != 0;
        // Preflight negative results: -2^(16N) cannot be represented.
        for pass in (if sign { 0 } else { 1 })..2 {
            let (mut ca, mut cb, mut cr) = (true, true, true);
            for i in 0..N {
                let x = Self::tc(self.words[i], self.negative, &mut ca);
                let y = Self::tc(b.words[i], b.negative, &mut cb);
                let v = Self::tc(op(x, y), sign, &mut cr);
                if pass == 1 {
                    out.words[i] = v
                }
            }
            if sign && cr {
                return Err(Error::Capacity);
            }
        }
        out.negative = sign;
        Ok(())
    }
    pub fn bit_and(&self, b: &Self, out: &mut Self) -> Status {
        self.bits(b, out, |x, y| x & y)
    }
    pub fn bit_or(&self, b: &Self, out: &mut Self) -> Status {
        self.bits(b, out, |x, y| x | y)
    }
    pub fn bit_xor(&self, b: &Self, out: &mut Self) -> Status {
        self.bits(b, out, |x, y| x ^ y)
    }
    pub fn bit_not(&self, out: &mut Self) -> Status {
        self.bits(self, out, |x, _| !x)
    }
    pub fn gcd(&self, b: &Self, out: &mut Self, tmp: &mut Self) {
        out.copy(self);
        tmp.copy(b);
        out.negative = false;
        tmp.negative = false;
        if out.empty() {
            out.copy(tmp);
            return;
        }
        if tmp.empty() {
            return;
        }
        let mut common = 0;
        while (out.words[0] | tmp.words[0]) & 1 == 0 {
            out.right();
            tmp.right();
            common += 1;
        }
        while out.words[0] & 1 == 0 {
            out.right()
        }
        while !tmp.empty() {
            while tmp.words[0] & 1 == 0 {
                tmp.right()
            }
            if out.magnitude_cmp(tmp) == Ordering::Greater {
                out.subtract(tmp);
                while out.words[0] & 1 == 0 {
                    out.right()
                }
            } else {
                tmp.subtract(out);
            }
        }
        for _ in 0..common {
            out.left()
        }
    }
    pub fn lcm(&self, b: &Self, out: &mut Self, work: &mut [Self; 3]) -> Status {
        if self.empty() || b.empty() {
            return out.load(&[], false);
        }
        let [g, q, r] = work;
        self.gcd(b, g, q);
        self.divrem(g, q, r)?;
        q.mul(b, out, g)?;
        out.negative = false;
        Ok(())
    }
    pub fn pow(&self, e: u16, out: &mut Self, work: &mut [Self; 3]) -> Status {
        let [a, t, s] = work;
        a.load(&[1], false)?;
        for i in (0..16 - e.leading_zeros()).rev() {
            a.mul(a, t, s)?;
            if e & (1 << i) != 0 {
                t.mul(self, a, s)?;
            } else {
                a.copy(t)
            }
        }
        out.copy(a);
        Ok(())
    }
    /// Truncate toward zero for odd roots of negatives.
    pub fn rootrem(&self, k: u16, q: &mut Self, r: &mut Self, work: &mut [Self; 3]) -> Status {
        if k == 0 || (self.negative && k % 2 == 0) {
            return Err(Error::Domain);
        }
        q.load(&[], false)?;
        let n = self.length();
        if n > 0 {
            for i in (0..=(n - 1) / k as usize).rev() {
                let mask = 1 << (i % 16);
                q.words[i / 16] |= mask;
                if q.pow(k, r, work).is_err() || r.magnitude_cmp(self) == Ordering::Greater {
                    q.words[i / 16] ^= mask;
                }
            }
        }
        q.pow(k, r, work)?;
        work[0].copy(self);
        work[0].subtract(r);
        r.copy(&work[0]);
        r.negative = self.negative && !r.empty();
        q.negative = self.negative;
        Ok(())
    }
}
