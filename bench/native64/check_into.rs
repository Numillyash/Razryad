// Compiled after the allocation counter from bz_alloc.rs.
use razryad::BigUint as U;
fn main() {
    const S: u64 = 0xdeadbeefdeadbeef;
    assert_eq!(U::workspace_words(0), None);
    assert_eq!(U::workspace_words(usize::MAX), None);
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut fields = line.split_whitespace();
        let n: usize = fields.next().unwrap().parse().unwrap();
        assert_eq!(U::workspace_words(n), Some(2*n));
        let input: Vec<u64> = fields.map(|x| x.parse().unwrap()).collect();
        let (a,b) = input.split_at(2*n);
        let mut bad = b.to_vec();
        bad[n-1] ^= 1 << 63;
        let mut product = vec![S; 2*n+2];
        let mut quotient = vec![S; n+3];
        let mut remainder = vec![S; n+2];
        let mut scratch = vec![S; 2*n+2];
        let p = &mut product[1..=2*n];
        let q = &mut quotient[1..=n+1];
        let r = &mut remainder[1..=n];
        let w = &mut scratch[1..=2*n];
        CALLS.store(0,Relaxed);
        ACTIVE.store(true,Relaxed);
        assert!(U::divrem_into(a,b,&mut q[..n],r,w).is_none());
        assert!(U::divrem_into(a,b,q,&mut r[..n-1],w).is_none());
        assert!(U::divrem_into(a,b,q,r,&mut w[..2*n-1]).is_none());
        assert!(U::divrem_into(a,&bad,q,r,w).is_none());
        assert!(U::mul_into(&a[..n],b,&mut p[..2*n-1],w).is_none());
        assert!(U::mul_into(&a[..n],b,p,&mut w[..2*n-1]).is_none());
        for v in [&*p,&*q,&*r,&*w] { assert!(v.iter().all(|&x| x==S)); }
        U::mul_into(&a[..n],b,p,w).unwrap();
        U::divrem_into(a,b,q,r,w).unwrap();
        ACTIVE.store(false,Relaxed);
        assert_eq!(CALLS.load(Relaxed),0);
        for x in p.iter().chain(q.iter()).chain(r.iter()) { print!("{} ",x); }
        for v in [&product,&quotient,&remainder,&scratch] {
            assert_eq!(v[0],S);
            assert_eq!(v[v.len()-1],S);
        }
        println!();
    }
}
