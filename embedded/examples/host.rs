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
        let shift = fields.next().unwrap() as usize;
        let e = fields.next().unwrap();
        let mut work = std::array::from_fn(|_| Fixed::<N>::zero());
        for op in 0..14 {
            reset(&mut x, &a);
            reset(&mut y, &b);
            let status = match op {
                0 => a.add(&b, &mut x),
                1 => a.sub(&b, &mut x),
                2 => a.mul(&b, &mut x, &mut y),
                3 => a.divrem(&b, &mut x, &mut y),
                4 => a.bit_and(&b, &mut x),
                5 => a.bit_or(&b, &mut x),
                6 => a.bit_xor(&b, &mut x),
                7 => a.bit_not(&mut x),
                8 => a.shl(shift, &mut x),
                9 => {
                    a.shr(shift, &mut x);
                    Ok(())
                }
                10 => {
                    a.gcd(&b, &mut x, &mut y);
                    Ok(())
                }
                11 => a.lcm(&b, &mut x, &mut work),
                12 => a.pow(e, &mut x, &mut work),
                _ => a.rootrem(e, &mut x, &mut y, &mut work),
            };
            if let Err(e) = &status {
                assert_eq!(
                    *e,
                    if op == 3 {
                        Error::DivisionByZero
                    } else if op == 13 {
                        Error::Domain
                    } else {
                        Error::Capacity
                    }
                );
            }
            write!(out, " {}", status.is_ok() as u8).unwrap();
            for v in [&x, &y]
                .iter()
                .take(if op == 3 || op == 13 { 2 } else { 1 })
            {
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
