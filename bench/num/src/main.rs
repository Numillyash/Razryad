//! Benchmark-only driver; inputs are valid positive pairs from compare.py.
use num_bigint::BigInt;
use num_integer::Integer;
use std::hint::black_box;
use std::io::{self, Read};
use std::time::Instant;

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let mut tokens = input.split_whitespace();
    while let Some(op) = tokens.next() {
        let n: usize = tokens.next().unwrap().parse().unwrap();
        let repeats: usize = tokens.next().unwrap().parse().unwrap();
        let pairs: Vec<_> = (0..n)
            .map(|_| {
                let a: BigInt = tokens.next().unwrap().parse().unwrap();
                let b: BigInt = tokens.next().unwrap().parse().unwrap();
                let e = if op == "pow" {
                    u32::try_from(&b).unwrap()
                } else {
                    0
                };
                (a, b, e)
            })
            .collect();
        macro_rules! time_op {
            ($calc:expr, $format:expr) => {{
                let pass = || {
                    for p in &pairs {
                        black_box($calc(p));
                    }
                };
                pass();
                let start = Instant::now();
                for _ in 0..repeats {
                    pass();
                }
                println!("{}", start.elapsed().as_nanos());
                for p in &pairs {
                    println!("{}", $format($calc(p)));
                }
            }};
        }
        type Pair = (BigInt, BigInt, u32);
        if op == "divrem" {
            time_op!(
                |p: &Pair| p.0.div_rem(&p.1),
                |(q, r): (BigInt, BigInt)| format!("{q} {r}")
            );
        } else {
            let calc = |p: &Pair| match op {
                "add" => &p.0 + &p.1,
                "sub" => &p.0 - &p.1,
                "mul" => &p.0 * &p.1,
                "gcd" => p.0.gcd(&p.1),
                "lcm" => p.0.lcm(&p.1),
                "pow" => p.0.pow(p.2),
                _ => panic!("unsupported op"),
            };
            time_op!(calc, |v: BigInt| v);
        }
    }
}
