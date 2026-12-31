            let h = n / 2;
            let bh = Self::from_words(other.words[h..].to_vec());
            let bl = Self::from_words(other.words[..h].to_vec());
            // The upper dividend becomes the running remainder, then the output.
            let mut u = Self::from_words(Vec::with_capacity(n + 1));
            u.words.extend_from_slice(&self.words[n..]);
            let subtract = |u: &mut Self, rhs: &Self| {
                // Both calls have u >= rhs. No borrow can escape.
                let mut borrow = false;
                let (low, high) = u.words.split_at_mut(rhs.words.len());
                for (x, &y) in low.iter_mut().zip(&rhs.words) {
                    let (diff, b1) = x.overflowing_sub(y);
                    let (diff, b2) = diff.overflowing_sub(borrow as u64);
                    *x = diff;
                    borrow = b1 || b2;
                }
                for x in high {
                    if !borrow { break; }
                    (*x, borrow) = x.overflowing_sub(1);
                }
                debug_assert!(!borrow);
                words::trim(&mut u.words);
            };
            let carry = &u >= other;
            if carry { subtract(&mut u, other); }
            let mut step = |offset: usize| -> Option<Self> {
                let (mut digit, mut rest) = u.divrem(&bh)?;
                if digit.words.len() > h {
                    digit = Self::from_words(vec![u64::MAX; h]);
                    rest = u.sub(&digit.mul(&bh))?;
                }
                // u is dead after estimation. Borrow the low block directly.
                u.words.clear();
                u.words.extend_from_slice(&self.words[offset..offset+h]);
                u.words.extend_from_slice(&rest.words);
                words::trim(&mut u.words);
                let product = digit.mul(&bl);
                while u < product {
                    digit = digit.sub(&Self::from_words(vec![1]))?;
                    u = u.add(other);
                }
                subtract(&mut u, &product);
                Some(digit)
            };
            let high = step(h)?;
            let low = step(0)?;
            let mut out = Vec::with_capacity(n + carry as usize);
            out.extend_from_slice(&low.words);
            out.resize(h, 0);
            out.extend_from_slice(&high.words);
            if carry {
                out.resize(n, 0);
                out.push(1);
            }
            return Some((Self::from_words(out), u));
        }
