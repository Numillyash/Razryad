use razryad_fixed::{words::Logic, Error};
use std::io::{self, BufRead};

fn emit<T: std::fmt::Display>(z: &[T]) {
    for x in z {
        print!(" {}", x);
    }
}
macro_rules! run {
    ($w:ty,$m:ident,$fields:expr,$n:expr,$k:expr) => {{
        use razryad_fixed::words::$m::*;
        let n = $n;
        let v: Vec<$w> = $fields.map(|x| x.parse().unwrap()).collect();
        let (a, b) = v.split_at(n);
        let mut z = vec![77; 2 * n + 1];
        let mut r = vec![77; n + 1];
        assert_eq!(add_into(a, b, &mut z[..n]), Err(Error::Capacity));
        assert_eq!(mul_into(a, b, &mut z[..2 * n - 1]), Err(Error::Capacity));
        assert_eq!(
            divrem_into(a, b, &mut z, &mut r[..n - 1]),
            Err(Error::Capacity)
        );
        assert!(z.iter().chain(&r).all(|&x| x == 77));
        let c = compare(a, b).unwrap();
        print!("{}", c as i8);
        add_into(a, b, &mut z).unwrap();
        emit(&z[..n + 1]);
        if c.is_lt() {
            assert_eq!(sub_into(a, b, &mut z), Err(Error::Domain));
            sub_into(b, a, &mut z).unwrap();
        } else {
            sub_into(a, b, &mut z).unwrap();
        }
        emit(&z[..n]);
        for op in [Logic::And, Logic::Or, Logic::Xor] {
            logic_into(a, b, op, &mut z).unwrap();
            emit(&z[..n]);
        }
        not_into(a, &mut z).unwrap();
        emit(&z[..n]);
        for left in [true, false] {
            shift_into(a, $k, left, &mut z).unwrap();
            emit(&z[..n]);
        }
        mul_into(a, b, &mut z).unwrap();
        emit(&z[..2 * n]);
        let mut q = vec![77; 2 * n];
        if b.iter().all(|&x| x == 0) {
            assert_eq!(
                divrem_into(a, b, &mut q, &mut r),
                Err(Error::DivisionByZero)
            );
            assert!(q.iter().chain(&r).all(|&x| x == 77));
            print!(" zero");
        } else {
            divrem_into(&z[..2 * n], b, &mut q, &mut r).unwrap();
            assert_eq!(&q[..n], a);
            assert!(q[n..].iter().chain(&r[..n]).all(|&x| x == 0));
            divrem_into(a, b, &mut z, &mut r).unwrap();
            emit(&z[..n]);
            emit(&r[..n]);
        }
        assert_eq!((z[2 * n], r[n]), (77, 77));
        println!();
    }};
}
fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut fields = line.split_whitespace();
        let w = fields.next().unwrap();
        let n: usize = fields.next().unwrap().parse().unwrap();
        let k: usize = fields.next().unwrap().parse().unwrap();
        match w {
            "8" => run!(u8, w8, fields, n, k),
            "16" => run!(u16, w16, fields, n, k),
            "32" => run!(u32, w32, fields, n, k),
            _ => panic!(),
        }
    }
}
