    pub fn shl(&self, k: u32) -> Self {
        if k == 0 {
            return self.clone();
        }
        let w = self.mag.words();
        if w.is_empty() {
            return Self {
                sign: self.sign,
                mag: BigUint::from_words(Vec::new()),
            };
        }
        let n = w.len();
        let ws = (k as usize) / 64;
        let bs = (k as usize) % 64;
        let mut out: Vec<u64> = vec![0u64; n + ws + 1];
        if bs == 0 {
            out[ws..ws + n].copy_from_slice(w);
            out.pop(); // no carry word
        } else {
            let mut carry = 0u64;
            for (i, &cur) in w.iter().enumerate() {
                out[ws + i] = (cur << bs) | carry;
                carry = cur >> (64 - bs);
            }
            out[n + ws] = carry;
            if carry == 0 {
                out.pop();
            }
        }
        Self {
            sign: self.sign,
            mag: BigUint::from_words(out),
        }
    }

    /// Floor division: if a negative input lost any bit, increment the magnitude.
    pub fn shr(&self, k: u32) -> Self {
        if k == 0 {
            return self.clone();
        }
        let w = self.mag.words();
        let n = w.len();
        if n == 0 {
            return Self::zero();
        }
        let k = k as usize;
        if k / 64 >= n {
            if self.sign < 0 {
                return Self {
                    sign: -1,
                    mag: BigUint::from_words(vec![1]),
                };
            }
            return Self::zero();
        }
        let ws = k / 64;
        let bs = k % 64;
        let m = n - ws;
        let round = self.sign < 0 && Self::buf_ctz(w) < k;
        let mut out = Vec::with_capacity(m + usize::from(round));
        if bs == 0 {
            out.extend_from_slice(&w[ws..]);
        } else {
            out.extend(w[ws..].windows(2).map(|p| (p[0] >> bs) | (p[1] << (64 - bs))));
            out.push(w[n - 1] >> bs);
        }
        if round {
            out.push(0);
            let mut carry = 1u64;
            for slot in out.iter_mut() {
                if carry == 0 {
                    break;
                }
                let (sum, overflow) = slot.overflowing_add(1);
                *slot = sum;
                carry = u64::from(overflow);
            }
        }
        Self {
            sign: self.sign,
            mag: BigUint::from_words(out),
        }
    }
