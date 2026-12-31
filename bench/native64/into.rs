    /// Common W64 scratch length for normalized division and equal-size product.
    pub fn workspace_words(n: usize) -> Option<usize> {
        if n == 0 || n > usize::MAX / 16 { None } else { Some(2*n) }
    }

    pub fn mul_into(a: &[u64], b: &[u64], out: &mut [u64], work: &mut [u64]) -> Option<()> {
        let count = Self::workspace_words(b.len())?;
        if a.len() != b.len() || out.len() < count || work.len() < count { return None; }
        karatsuba::w64::multi(a,b,&mut out[..count],&mut work[..count],24);
        Some(())
    }

    pub fn divrem_into(a: &[u64], b: &[u64], q: &mut [u64], r: &mut [u64],
                       work: &mut [u64]) -> Option<()> {
        let n = b.len();
        let count = Self::workspace_words(n)?;
        if a.len() < n || a.len() > count || q.len() <= n || r.len() < n ||
            work.len() < count || b[n-1] >> 63 == 0 { return None; }
        let q = &mut q[..n+1];
        let r = &mut r[..n];
        q.fill(0);
        r.fill(0);
        if n == 1 {
            let x = a[0] as u128 | ((a.get(1).copied().unwrap_or(0) as u128) << 64);
            let d = x / b[0] as u128;
            q[0] = d as u64;
            q[1] = (d >> 64) as u64;
            r[0] = (x % b[0] as u128) as u64;
            return Some(());
        }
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
        r[..a.len()-n].copy_from_slice(&a[n..]);
        if ge(r,b) {
            sub(r,b);
            q[n] = 1;
        }
        divide(r,&a[..n],b,&mut q[..n],&mut work[..count]);
        Some(())
    }
