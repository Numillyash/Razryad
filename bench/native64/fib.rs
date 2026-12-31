    pub fn fibonacci(n: u32) -> Self {
        const PREFIX_MAX: u32 = 92;
        // Least shift bringing the index prefix into native u64 range.
        let mut t = 0u32;
        while (n >> t) > PREFIX_MAX {
            t += 1;
        }
        // (F(p), F(p+1)) by the same fast doubling, in native u64.
        let p = n >> t;
        let (mut fa, mut fb): (u64, u64) = (0, 1);
        for i in (0..32 - p.leading_zeros()).rev() {
            let c = fa * (fb + fb - fa); // F(2k)
            let d = fa * fa + fb * fb;   // F(2k+1)
            if (p >> i) & 1 == 1 {
                fa = d;
                fb = c + d;
            } else {
                fa = c;
                fb = d;
            }
        }
        let mut a = BigUint::from_words(vec![fa]);
        if t==0 {return Self::from_magnitude(a);}
        let mut b = BigUint::from_words(vec![fb]);
        // Consume the remaining t bits (t == 0 runs zero iterations).
        let mut i = t;
        while i > 0 {
            i -= 1;
            if i==0 {
                return Self::from_magnitude(if n&1==1 {
                    a.square().add(&b.square())
                } else {
                    a.mul(&b.add(&b).sub(&a).expect("2F(k+1) >= F(k)"))
                });
            }
            let c = a.mul(&b.add(&b).sub(&a).expect("2F(k+1) >= F(k)"));
            let d = a.square().add(&b.square());
            (a, b) = if (n >> i) & 1 == 1 {
                let sum = c.add(&d);
                (d, sum)
            } else {
                (c, d)
            };
        }
        Self::from_magnitude(a)
    }
