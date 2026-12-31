    pub fn parse(s: &str) -> Option<Self> {
        if s.is_empty() || !s.bytes().all(|c| c.is_ascii_digit()) {
            return None;
        }
        // Radix 10^19: the largest chunk fits one u64 word.
        const DEC_BASE: u64 = 10_000_000_000_000_000_000;
        let mut w: Vec<u64> = Vec::with_capacity(s.len()/19+1);
        let n = s.len();
        // Right-aligned chunks of 19 digits; the first chunk is short
        // unless n is a multiple of 19.
        let mut i = 0;
        let mut take = if n % 19 == 0 { 19 } else { n % 19 };
        while i < n {
            let mut chunk: u64 = 0;
            for b in s[i..i + take].bytes() {
                chunk = chunk * 10 + u64::from(b - b'0');
            }
            i += take;
            take = 19;
            // w = w * base + chunk in place; the carry stays below base
            // (< 2^64), so at most one word is appended per chunk.
            let mut carry: u128 = chunk as u128;
            for word in w.iter_mut() {
                let cur = *word as u128 * DEC_BASE as u128 + carry;
                *word = cur as u64;
                carry = cur >> 64;
            }
            if carry > 0 {
                w.push(carry as u64);
            }
        }
        words::trim(&mut w);
        Some(Self { words: w })
    }

    /// Canonical decimal string.
    pub fn to_dec(&self) -> String {
        if self.words.is_empty() {
            return String::from("0");
        }
        // Radix 10^19: in-place single-word long division on a clone.
        const DEC_BASE: u128 = 10_000_000_000_000_000_000;
        let mut w = self.words.clone();
        let mut chunks: Vec<u64> = Vec::new(); // least significant first
        let mut len = w.len();
        while len > 0 {
            // rem < DEC_BASE is the loop invariant that keeps each
            // quotient digit inside one word: (rem << 64) | word
            // < DEC_BASE * 2^64.
            let mut rem: u128 = 0;
            for i in (0..len).rev() {
                let cur = (rem << 64) | w[i] as u128;
                let (q, r) = (cur / DEC_BASE, cur % DEC_BASE);
                w[i] = q as u64;
                rem = r;
            }
            chunks.push(rem as u64);
            while len > 0 && w[len - 1] == 0 {
                len -= 1;
            }
        }
        // Append from the most significant chunk down; no front prepends.
        let mut out = String::new();
        let mut buf = [0u8; 20];
        let mut top = chunks[chunks.len() - 1];
        let mut bl = 0;
        while top > 0 {
            buf[bl] = b'0' + (top % 10) as u8;
            bl += 1;
            top /= 10;
        }
        out.reserve((chunks.len() - 1) * 19 + bl);
        for j in (0..bl).rev() {
            out.push(buf[j] as char);
        }
        for ci in (0..chunks.len() - 1).rev() {
            let mut v = chunks[ci];
            let mut bl = 0;
            while v > 0 {
                buf[bl] = b'0' + (v % 10) as u8;
                bl += 1;
                v /= 10;
            }
            for _ in 0..19 - bl {
                out.push('0');
            }
            for j in (0..bl).rev() {
                out.push(buf[j] as char);
            }
        }
        out
    }
