        if n <= 10000 && k >= 64 && 40*k >= n && (k >= 96 || n <= 1024) {
            // 1. Sieve of Eratosthenes up to n.
            let mut composite = vec![false; n as usize + 1];
            let mut p = 2u32;
            while p * p <= n {
                if !composite[p as usize] {
                    let mut m = p * p;
                    while m <= n {
                        composite[m as usize] = true;
                        m += p;
                    }
                }
                p += 1;
            }
            // 2. Legendre exponents; 3. pack p^e into u64 factors.
            let mut factors: Vec<u64> = Vec::new();
            let mut v: u64 = 1;
            for p in 2..=n {
                if composite[p as usize] {
                    continue;
                }
                // v_p(n!) - v_p(k!) - v_p((n-k)!); each floor difference
                // is 0 or 1, so the running sum never underflows.
                let mut e: u64 = 0;
                let mut q = p as u64;
                while q <= n as u64 {
                    e += n as u64 / q - k as u64 / q - (n - k) as u64 / q;
                    q *= p as u64;
                }
                if e == 0 {
                    continue;
                }
                // Pack consecutive factors across primes until the next product overflows.
                for _ in 0..e {
                    if (v as u128) * (p as u128) > u64::MAX as u128 {
                        factors.push(v);
                        v = 1;
                    }
                    v *= u64::from(p);
                }
            }
            factors.push(v);
            // Balanced product: pair adjacent factors level by level.
            let mut level: Vec<BigUint> =
                factors.into_iter().map(|f| BigUint::from_words(vec![f])).collect();
            while level.len() > 1 {
                let mut next: Vec<BigUint> = Vec::with_capacity((level.len() + 1) / 2);
                let mut i = 0;
                while i < level.len() {
                    if i + 1 == level.len() {
                        next.push(std::mem::replace(&mut level[i], BigUint::zero()));
                    } else {
                        next.push(level[i].mul(&level[i + 1]));
                    }
                    i += 2;
                }
                level = next;
            }
            return Self::from_magnitude(level.into_iter().next().unwrap());
        }
