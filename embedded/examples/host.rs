use razryad_fixed::{Error, Fixed};
use std::io::{self, BufRead, Write};

fn run<const N: usize>() {
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut fields = line.split_whitespace().map(|s| s.parse::<u16>().unwrap());
        let mut read = || {
            let neg = fields.next().unwrap();
            let words: [u16; N] = std::array::from_fn(|_| fields.next().unwrap());
            let mut v = Fixed::zero();
            v.load(&words, neg != 0).unwrap();
            v
        };
        let (a, b) = (read(), read());
        let mut x = Fixed::<N>::zero();
        let mut y = Fixed::<N>::zero();
        let reset = |v: &mut Fixed<N>, src: &Fixed<N>| v.load(src.words(), src.negative()).unwrap();
        reset(&mut x, &a);
        assert_eq!(x.load(&[0; 257], false), Err(Error::Capacity));
        assert_eq!(x.compare(&a), std::cmp::Ordering::Equal);
        write!(out, "{}", a.compare(&b) as i8).unwrap();
        for op in 0..4 {
            reset(&mut x, &a);
            reset(&mut y, &b);
            let status = match op {
                0 => a.add(&b, &mut x),
                1 => a.sub(&b, &mut x),
                2 => a.mul(&b, &mut x, &mut y),
                _ => a.divrem(&b, &mut x, &mut y),
            };
            if let Err(e) = &status {
                assert_eq!(
                    *e,
                    if op == 3 {
                        Error::DivisionByZero
                    } else {
                        Error::Capacity
                    }
                );
            }
            write!(out, " {}", status.is_ok() as u8).unwrap();
            for v in [&x, &y].iter().take(if op == 3 { 2 } else { 1 }) {
                write!(out, " {}", v.negative() as u8).unwrap();
                for w in v.words() {
                    write!(out, " {w}").unwrap();
                }
            }
        }
        writeln!(out).unwrap();
    }
}
fn main() {
    match std::env::args().nth(1).unwrap().as_str() {
        "1" => run::<1>(),
        "8" => run::<8>(),
        "32" => run::<32>(),
        "128" => run::<128>(),
        _ => panic!(),
    }
}
