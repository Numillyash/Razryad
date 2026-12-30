//! replay - stdin driver for the Razryad Core benchmark protocol.
//! Lines: "op a [b]". Output: one line with decimal result(s) separated by
//! spaces, or division_by_zero / domain / invalid. Run with:
//!   cargo run --release --example replay
use razryad::{BigInt, BigUint};
use std::io::{self, BufRead, Write};

const FACTORIAL_MAX: u64 = 10_000;
const POW_MAX: u64 = 10_000;

fn split(line: &str) -> Vec<&str> {
    line.split_whitespace().collect()
}

fn factorial_arg(token: &str) -> Result<u64, ()> {
    // Unparseable tokens are invalid; out-of-range values are domain errors.
    let value: BigInt = token.parse().map_err(|_| ())?;
    if value.sign() < 0 {
        return Err(());
    }
    let bound = BigUint::parse(&FACTORIAL_MAX.to_string()).unwrap();
    if value.magnitude() > &bound {
        return Err(());
    }
    // The bound is tiny, so the magnitude fits in one word.
    let words = value.magnitude().words();
    Ok(if words.is_empty() { 0 } else { words[0] as u64 })
}

fn pow_arg(token: &str) -> Result<u64, ()> {
    // Unparseable tokens are invalid; out-of-range values are domain
    // errors. The bound is tiny, so the magnitude fits in one word.
    let value: BigInt = token.parse().map_err(|_| ())?;
    if value.sign() < 0 {
        return Err(());
    }
    let bound = BigUint::parse(&POW_MAX.to_string()).unwrap();
    if value.magnitude() > &bound {
        return Err(());
    }
    let words = value.magnitude().words();
    Ok(if words.is_empty() { 0 } else { words[0] as u64 })
}

fn main() {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = stdout.lock();
    for line in stdin.lock().lines() {
        let line = line.expect("stdin read failed");
        let tokens = split(&line);
        if tokens.is_empty() {
            continue; // skip blank lines
        }
        let op = tokens[0];
        let result: String = match op {
            "add" | "sub" | "mul" => {
                if tokens.len() != 3 {
                    "invalid".into()
                } else {
                    match (tokens[1].parse::<BigInt>(), tokens[2].parse::<BigInt>()) {
                        (Ok(a), Ok(b)) => match op {
                            "add" => a.add(&b).to_dec(),
                            "sub" => a.sub(&b).to_dec(),
                            _ => a.mul(&b).to_dec(),
                        },
                        _ => "invalid".into(),
                    }
                }
            }
            "cmp" => {
                if tokens.len() != 3 {
                    "invalid".into()
                } else {
                    match (tokens[1].parse::<BigInt>(), tokens[2].parse::<BigInt>()) {
                        (Ok(a), Ok(b)) => match a.cmp(&b) {
                            std::cmp::Ordering::Less => "-1".into(),
                            std::cmp::Ordering::Equal => "0".into(),
                            std::cmp::Ordering::Greater => "1".into(),
                        },
                        _ => "invalid".into(),
                    }
                }
            }
            "divrem" => {
                if tokens.len() != 3 {
                    "invalid".into()
                } else {
                    match (tokens[1].parse::<BigInt>(), tokens[2].parse::<BigInt>()) {
                        (Ok(a), Ok(b)) => match a.divrem(&b) {
                            Some((q, r)) => format!("{q} {r}"),
                            None => "division_by_zero".into(),
                        },
                        _ => "invalid".into(),
                    }
                }
            }
            "sqrtrem" => {
                if tokens.len() != 2 {
                    "invalid".into()
                } else {
                    match tokens[1].parse::<BigInt>() {
                        Ok(a) => match a.sqrtrem() {
                            Some((s, r)) => format!("{s} {r}"),
                            None => "domain".into(),
                        },
                        Err(_) => "invalid".into(),
                    }
                }
            }
            "factorial" => {
                if tokens.len() != 2 {
                    "invalid".into()
                } else {
                    match factorial_arg(tokens[1]) {
                        Ok(n) => match BigInt::factorial(n as u32) {
                            Some(f) => f.to_dec(),
                            None => "domain".into(),
                        },
                        Err(()) => {
                            // Distinguish garbage (invalid) from range (domain).
                            if tokens[1].parse::<BigInt>().is_ok() {
                                "domain".into()
                            } else {
                                "invalid".into()
                            }
                        }
                    }
                }
            }
            "pow" => {
                if tokens.len() != 3 {
                    "invalid".into()
                } else {
                    match tokens[1].parse::<BigInt>() {
                        Err(_) => "invalid".into(),
                        Ok(a) => match pow_arg(tokens[2]) {
                            Ok(e) => a.pow(e as u32).to_dec(),
                            Err(()) => {
                                // Distinguish garbage from range.
                                if tokens[2].parse::<BigInt>().is_ok() {
                                    "domain".into()
                                } else {
                                    "invalid".into()
                                }
                            }
                        },
                    }
                }
            }
            "gcd" | "lcm" => {
                if tokens.len() != 3 {
                    "invalid".into()
                } else {
                    match (tokens[1].parse::<BigInt>(), tokens[2].parse::<BigInt>()) {
                        (Ok(a), Ok(b)) => {
                            if op == "gcd" {
                                a.gcd(&b).to_dec()
                            } else {
                                a.lcm(&b).to_dec()
                            }
                        }
                        _ => "invalid".into(),
                    }
                }
            }
            "neg" | "square" => {
                if tokens.len() != 2 {
                    "invalid".into()
                } else {
                    match tokens[1].parse::<BigInt>() {
                        Ok(a) if op == "square" => a.square().to_dec(),
                        Ok(a) => a.neg().to_dec(),
                        Err(_) => "invalid".into(),
                    }
                }
            }
            "parse" => {
                if tokens.len() != 2 {
                    "invalid".into()
                } else {
                    match tokens[1].parse::<BigInt>() {
                        Ok(a) => a.to_dec(),
                        Err(_) => "invalid".into(),
                    }
                }
            }
            "all" => {
                if tokens.len() != 3 {
                    "invalid".into()
                } else {
                    match (tokens[1].parse::<BigInt>(), tokens[2].parse::<BigInt>()) {
                        (Ok(a), Ok(b)) => {
                            let mut fields = vec![
                                a.to_dec(),
                                b.to_dec(),
                                match a.cmp(&b) {
                                    std::cmp::Ordering::Less => "-1".into(),
                                    std::cmp::Ordering::Equal => "0".into(),
                                    std::cmp::Ordering::Greater => "1".into(),
                                },
                                a.neg().to_dec(),
                                a.add(&b).to_dec(),
                                a.sub(&b).to_dec(),
                                a.mul(&b).to_dec(),
                            ];
                            match a.divrem(&b) {
                                Some((q, r)) => {
                                    fields.push(q.to_dec());
                                    fields.push(r.to_dec());
                                }
                                None => fields.push("division_by_zero".into()),
                            }
                            fields.join(" ")
                        }
                        _ => "invalid".into(),
                    }
                }
            }
            _ => "invalid".into(),
        };
        writeln!(out, "{result}").expect("stdout write failed");
    }
}
