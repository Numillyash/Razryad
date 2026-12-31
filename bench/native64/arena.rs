            fn ge(x: &[u64], y: &[u64]) -> bool {
                x.iter().rev().cmp(y.iter().rev()).is_ge()
            }
            fn sub(x: &mut [u64], y: &[u64]) -> u64 {
                let mut borrow = 0u64;
                for (a, &b) in x.iter_mut().zip(y) {
                    let d = (*a as u128).wrapping_sub(b as u128 + borrow as u128);
                    *a = d as u64;
                    borrow = (d >> 127) as u64;
                }
                borrow
            }
            fn add(x: &mut [u64], y: &[u64]) -> u64 {
                let mut carry = 0u64;
                for (a, &b) in x.iter_mut().zip(y) {
                    let z = *a as u128 + b as u128 + carry as u128;
                    *a = z as u64;
                    carry = (z >> 64) as u64;
                }
                carry
            }
            // (r,lo) / v, r < v. q and r have n words, work has 2n.
            fn divide(r: &mut [u64], lo: &[u64], v: &[u64], q: &mut [u64], work: &mut [u64]) {
                let n = v.len();
                if n <= LEAF || n % 2 != 0 {
                    let ua = &mut work[..2*n];
                    ua[..n].copy_from_slice(lo);
                    ua[n..].copy_from_slice(r);
                    let digits = n;
                    // KNUTH
                    r.copy_from_slice(&ua[..n]);
                    return;
                }
                let h = n/2;
                for offset in [h, 0] {
                    let d = &mut q[offset..offset+h];
                    let (low, high) = r.split_at_mut(h);
                    let extra = if ge(high, &v[h..]) {
                        // Equal upper blocks: cap the estimate at B-1.
                        d.fill(u64::MAX);
                        high.copy_from_slice(low);
                        add(high, &v[h..])
                    } else {
                        divide(high, low, &v[h..], d, &mut work[..n]);
                        0
                    };
                    low.copy_from_slice(&lo[offset..offset+h]);
                    let (product, scratch) = work.split_at_mut(n);
                    karatsuba::w64::multi(d, &v[..h], product, scratch, 24);
                    let mut negative = sub(r, product) > extra;
                    while negative {
                        for word in d.iter_mut() {
                            let old = *word;
                            *word = old.wrapping_sub(1);
                            if old != 0 { break; }
                        }
                        negative = add(r,v) == 0;
                    }
                }
            }
            let mut work = vec![0; 2*n];
            let mut q = vec![0; n+1];
            let mut r = vec![0; n];
            r[..self.words.len()-n].copy_from_slice(&self.words[n..]);
            if ge(&r, &other.words) {
                sub(&mut r, &other.words);
                q[n] = 1;
            }
            divide(&mut r, &self.words[..n], &other.words, &mut q[..n], &mut work);
            return Some((Self::from_words(q), Self::from_words(r)));
        }
