use std::io::{self, BufRead};

macro_rules! run {
    ($w:ty,$m:ident,$fields:expr,$n:expr,$e:expr,$d:expr,$f:expr) => {{
        use razryad_fixed::words::$m::*;
        let n=$n;
        let v:Vec<$w>=$fields.map(|x|x.parse().unwrap()).collect();
        let (a,b)=v.split_at(n);
        let mut z=vec![77;n+1];
        let mut r=vec![77;n+1];
        let mut w=vec![77;4*n+1];
        assert_eq!(math_words(n),Some(4*n));
        assert_eq!(math_words(usize::MAX),None);
        let small=&mut w[..4*n-1];
        assert!(gcd_into(a,b,&mut z,small).is_err());
        assert!(lcm_into(a,b,&mut z,small).is_err());
        assert!(pow_into(a,$e,&mut z,small).is_err());
        assert!(factorial_into($f,&mut z[..n],small).is_err());
        assert!(rootrem_into(a,2,&mut z,&mut r,small).is_err());
        assert!(z.iter().chain(&r).all(|&x|x==77));
        let emit=|ok:bool,v:&mut [$w]|{
            if !ok {print!(" err");}
            for x in &mut v[..n] {
                if ok {print!(" {}",x);} else {assert_eq!(*x,77);}
                *x=77;
            }
            assert_eq!(v[n],77);
        };
        let work=&mut w[..4*n];
        emit(gcd_into(a,b,&mut z,work).is_ok(),&mut z);
        emit(lcm_into(a,b,&mut z,work).is_ok(),&mut z);
        emit(pow_into(a,$e,&mut z,work).is_ok(),&mut z);
        emit(factorial_into($f,&mut z[..n],work).is_ok(),&mut z);
        let ok=rootrem_into(a,$d,&mut z,&mut r,work).is_ok();
        emit(ok,&mut z); emit(ok,&mut r);
        assert_eq!(w[4*n],77);
        println!();
    }};
}
fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut fields = line.split_whitespace();
        let width = fields.next().unwrap();
        let n: usize = fields.next().unwrap().parse().unwrap();
        let e: u16 = fields.next().unwrap().parse().unwrap();
        let d: u16 = fields.next().unwrap().parse().unwrap();
        let f: u16 = fields.next().unwrap().parse().unwrap();
        match width {
            "8" => run!(u8, w8, fields, n, e, d, f),
            "16" => run!(u16, w16, fields, n, e, d, f),
            "32" => run!(u32, w32, fields, n, e, d, f),
            _ => panic!(),
        }
    }
}
