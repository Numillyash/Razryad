        if degree as usize >= bits {
            let unit=Self {sign:self.sign,mag:BigUint::from_words(vec![1])};
            let rem=self.sub(&unit);
            return Some((unit,rem));
        }
        // For a tiny root of high degree a few bit trials are cheaper.
        if degree<=32 && (bits<=64 || degree<=16 || bits>10*degree as usize) {
            let k=degree as usize;
            let shift=bits.saturating_sub(64).div_ceil(k);
            let mut x = if bits >= 4096 {
                // Add one before restoring the dropped root words.
                let t = w.len()/(2*k);
                let high = Self::from_magnitude(BigUint::from_words(w[k*t..].to_vec()));
                let upper = high.rootrem(degree)?.0.mag.add(&BigUint::from_words(vec![1]));
                let mut v = vec![0; t];
                v.extend_from_slice(upper.words());
                Self::from_magnitude(BigUint::from_words(v))
            } else {
                let skip=shift*k;
                let (idx,off)=(skip/64,skip%64);
                let mut prefix=w[idx]>>off;
                if off!=0 && idx+1<w.len(){prefix|=w[idx+1]<<(64-off);}
                let mut lo=1u64;
                let mut hi=1u64<<(bits-skip).div_ceil(k);
                while hi-lo>1 {
                    let mid=(lo+hi)/2;
                    let mut v=1u128;
                    for _ in 0..degree {
                        if v>prefix as u128 {break}
                        v*=mid as u128;
                    }
                    if v<=prefix as u128 {lo=mid} else {hi=mid}
                }
                if shift==0 {
                    let x=Self {sign:self.sign,mag:BigUint::from_words(vec![lo])};
                    let rem=self.sub(&x.pow(degree));
                    return Some((x,rem));
                }
                let seed=(hi as u128)<<(shift%64);
                let mut digits=vec![0;shift/64];
                digits.push(seed as u64);
                if seed>>64!=0 {digits.push((seed>>64) as u64);}
                Self::from_magnitude(BigUint::from_words(digits))
            };
            let divisor=BigUint::from_words(vec![k as u64]);
            let factor=BigUint::from_words(vec![k as u64-1]);
            loop {
                let p=if degree==3 {x.square()} else {x.pow(degree-1)};
                let q=self.mag.divrem(&p.mag)?.0;
                let y=factor.mul(&x.mag).add(&q).divrem(&divisor)?.0;
                if y>=x.mag {
                    let rem=self.mag.sub(&x.mag.mul(&p.mag))?;
                    x.sign=self.sign;
                    let sign=if rem.is_zero(){1}else{self.sign};
                    return Some((x,Self {sign,mag:rem}));
                }
                x.mag=y;
            }
        }
