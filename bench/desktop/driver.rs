#[allow(dead_code)]
#[path = "../../rust/src/karatsuba.rs"]
mod kernel;
use razryad::BigUint;
use std::hint::black_box;
use std::io::{self, BufRead};
use std::time::Instant;

macro_rules! run {
    ($w:ty,$module:ident,$fields:expr,$read:expr) => {{
        let [n, leaf, count, reps, mode] = $fields;
        let mut pairs = Vec::new();
        for _ in 0..count {
            let line = $read.next().unwrap().unwrap();
            let numbers: Vec<Vec<$w>> = line
                .split_whitespace()
                .map(|s| {
                    s.as_bytes()
                        .rchunks(<$w>::BITS as usize / 4)
                        .map(|c| <$w>::from_str_radix(std::str::from_utf8(c).unwrap(), 16).unwrap())
                        .collect()
                })
                .collect();
            assert_eq!(numbers.len(), 3);
            assert_eq!(numbers[0].len(), n);
            assert_eq!(numbers[1].len(), n);
            assert_eq!(numbers[2].len(), 2 * n);
            pairs.push(numbers);
        }
        let size = kernel::work(n, leaf);
        let mut buf = vec![0; 2 * n];
        let mut scratch = vec![0; size];
        let mut pass = |verify: bool| {
            for pair in &pairs {
                let (a, b) = (&pair[0], &pair[1]);
                if mode == 0 {
                    kernel::$module::multi(a, b, &mut buf, &mut scratch, leaf);
                    black_box(&buf);
                    if verify {
                        assert_eq!(buf, pair[2]);
                    }
                } else if mode == 1 {
                    let mut out = vec![0; 2 * n];
                    let mut tmp = vec![0; size];
                    kernel::$module::multi(a, b, &mut out, &mut tmp, leaf);
                    black_box(&out);
                    if verify {
                        assert_eq!(out, pair[2]);
                    }
                } else {
                    unreachable!()
                }
            }
        };
        pass(true);
        let start = Instant::now();
        for _ in 0..reps {
            pass(false);
        }
        println!("{}", start.elapsed().as_nanos());
    }};
}

// Timed from existing W32 objects through a normalized W32 result.
fn objects(fields: [usize; 5], read: &mut impl Iterator<Item = io::Result<String>>) {
    let [n, leaf, count, reps, mode] = fields;
    let mut pairs = Vec::new();
    for _ in 0..count {
        let line = read.next().unwrap().unwrap();
        let numbers: Vec<_> = line
            .split_whitespace()
            .map(|s| {
                BigUint::from_words(
                    s.as_bytes()
                        .rchunks(8)
                        .map(|c| u32::from_str_radix(std::str::from_utf8(c).unwrap(), 16).unwrap())
                        .collect(),
                )
            })
            .collect();
        assert_eq!(numbers[0].words().len(), n);
        assert_eq!(numbers[1].words().len(), n);
        pairs.push(numbers);
    }
    let pass = |verify: bool| {
        for p in &pairs {
            let result = match mode {
                2 => p[0].mul(&p[1]),
                3 => razryad::karatsuba::mul32(&p[0], &p[1], leaf).unwrap(),
                4 => razryad::karatsuba::mul64(&p[0], &p[1], leaf).unwrap(),
                _ => unreachable!(),
            };
            black_box(&result);
            if verify {
                assert!(result == p[2]);
            }
        }
    };
    pass(true);
    let start = Instant::now();
    for _ in 0..reps {
        pass(false);
    }
    println!("{}", start.elapsed().as_nanos());
}

fn main() {
    let mut read = io::stdin().lock().lines();
    while let Some(header) = read.next() {
        let line = header.unwrap();
        let args: Vec<usize> = line
            .split_whitespace()
            .map(|s| s.parse().unwrap())
            .collect();
        let fields: [usize; 5] = args[1..].try_into().unwrap();
        if fields[4] >= 2 {
            objects(fields, &mut read)
        } else if args[0] == 32 {
            run!(u32, w32, fields, read)
        } else {
            run!(u64, w64, fields, read)
        }
    }
}
