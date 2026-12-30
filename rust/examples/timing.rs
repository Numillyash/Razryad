//! timing - stdin timing driver for the Razryad Core benchmark protocol.
//! Groups: a header line "op count repeats" followed by count lines "a b"
//! (signed decimal). For each group the pairs are preparsed, warmed up once,
//! then timed over repeats passes with Instant; every result goes through
//! black_box. No IO or formatting happens inside the timed loop. Output per
//! group: total elapsed integer ns, then one result line per pair (divrem
//! and sqrtrem emit two fields), computed outside the timer.
//! Ops: add sub mul square divrem gcd lcm pow (b preparsed as u32)
//!      sqrtrem (nonnegative a) factorial (a preparsed as u32).
//! Run with: cargo run --release --example timing
use razryad::BigInt;
use std::hint::black_box;
use std::io::{self, BufRead, Write};
use std::time::Instant;

#[derive(Clone, Copy)]
enum Op {
    Add,
    Sub,
    Mul,
    Square,
    DivRem,
    Gcd,
    Lcm,
    Pow,
    SqrtRem,
    Factorial,
}

struct Pair {
    a: BigInt,
    b: BigInt,
    // Preparsed small operand: pow takes u32(b), factorial takes u32(a).
    small: u32,
}

fn fatal(message: &str) -> ! {
    eprintln!("timing: {message}");
    std::process::exit(1);
}

fn split(line: &str) -> Vec<&str> {
    line.split_whitespace().collect()
}

fn parse_op(token: &str) -> Op {
    match token {
        "add" => Op::Add,
        "sub" => Op::Sub,
        "square" => Op::Square,
        "mul" => Op::Mul,
        "divrem" => Op::DivRem,
        "gcd" => Op::Gcd,
        "lcm" => Op::Lcm,
        "pow" => Op::Pow,
        "sqrtrem" => Op::SqrtRem,
        "factorial" => Op::Factorial,
        _ => fatal(&format!("unknown op: {token}")),
    }
}

fn checked_small(v: &BigInt) -> u32 {
    if v.sign() < 0 {
        fatal("negative argument");
    }
    let words = v.magnitude().words();
    match words {
        [] => 0,
        [w] => *w,
        _ => fatal("oversized argument"),
    }
}

// One pass over all pairs; the op is fixed for the whole group.
fn run_pass(op: Op, pairs: &[Pair]) {
    for p in pairs {
        match op {
            Op::Add => {
                black_box(p.a.add(&p.b));
            }
            Op::Sub => {
                black_box(p.a.sub(&p.b));
            }
            Op::Square => {
                black_box(p.a.square());
            }
            Op::Mul => {
                black_box(p.a.mul(&p.b));
            }
            Op::DivRem => {
                let (q, r) = p.a.divrem(&p.b).expect("nonzero divisor");
                black_box(&q);
                black_box(&r);
            }
            Op::Gcd => {
                black_box(p.a.gcd(&p.b));
            }
            Op::Lcm => {
                black_box(p.a.lcm(&p.b));
            }
            Op::Pow => {
                black_box(p.a.pow(p.small));
            }
            Op::SqrtRem => {
                let (s, r) = p.a.sqrtrem().expect("sqrtrem input is nonnegative");
                black_box(&s);
                black_box(&r);
            }
            Op::Factorial => {
                black_box(BigInt::factorial(p.small).expect("factorial bound"));
            }
        }
    }
}

// Result formatting happens outside the timed region only.
fn result_line(op: Op, p: &Pair) -> String {
    match op {
        Op::Add => p.a.add(&p.b).to_dec(),
        Op::Sub => p.a.sub(&p.b).to_dec(),
        Op::Square => p.a.square().to_dec(),
        Op::Mul => p.a.mul(&p.b).to_dec(),
        Op::DivRem => {
            let (q, r) = p.a.divrem(&p.b).expect("nonzero divisor");
            format!("{q} {r}")
        }
        Op::Gcd => p.a.gcd(&p.b).to_dec(),
        Op::Lcm => p.a.lcm(&p.b).to_dec(),
        Op::Pow => p.a.pow(p.small).to_dec(),
        Op::SqrtRem => {
            let (s, r) = p.a.sqrtrem().expect("sqrtrem input is nonnegative");
            format!("{s} {r}")
        }
        Op::Factorial => BigInt::factorial(p.small)
            .expect("factorial bound")
            .to_dec(),
    }
}

fn main() {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = stdout.lock();
    // One lock for the whole run; pair lines come from the same iterator.
    let mut lines = stdin.lock().lines();
    while let Some(line) = lines.next() {
        let line = line.expect("stdin read failed");
        if line.trim().is_empty() {
            continue; // skip blank lines
        }
        let header = split(&line);
        if header.len() != 3 {
            fatal("header must be 'op count repeats'");
        }
        let op = parse_op(header[0]);
        let count: u64 = header[1].parse().expect("count must be a number");
        let repeats: u64 = header[2].parse().expect("repeats must be a number");

        // Preparse every pair once; parsing never enters the timed region.
        let mut pairs: Vec<Pair> = Vec::with_capacity(count as usize);
        for _ in 0..count {
            let line = lines
                .next()
                .expect("stdin read failed")
                .expect("stdin read failed");
            let t = split(&line);
            if t.len() != 2 {
                fatal("pair line must be 'a b'");
            }
            let a = BigInt::parse(t[0]).expect("a must be a signed decimal");
            let b = BigInt::parse(t[1]).expect("b must be a signed decimal");
            let small = match op {
                Op::Pow => checked_small(&b),
                Op::Factorial => checked_small(&a),
                _ => 0,
            };
            pairs.push(Pair { a, b, small });
        }

        // Warm up once so first-touch costs stay out of the timed region.
        run_pass(op, &pairs);

        // Timed region: repeats full passes over all pairs, nothing else.
        let start = Instant::now();
        for _ in 0..repeats {
            run_pass(op, &pairs);
        }
        let elapsed_ns = start.elapsed().as_nanos();

        writeln!(out, "{elapsed_ns}").expect("stdout write failed");
        for p in &pairs {
            writeln!(out, "{}", result_line(op, p)).expect("stdout write failed");
        }
    }
}
