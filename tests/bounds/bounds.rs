// bounds.rs — RZ-Q168: public API bound tests, external crate razryad.
// Build: rustc --edition 2021 --extern razryad=<librazryad.rlib> bounds.rs -o bounds
// Run: ./bounds   (exit 0 = all pass). No unsafe, no dynamic test
// generation, no assert(): every mismatch prints a diagnostic and the
// program exits 1. Mirrors bounds.cpp case-for-case; domain errors are
// Option::None here (std::domain_error in C++). Inputs stay bounded:
// no huge non-zero shl, no 2^huge pow, no binomial with large k.
use razryad::BigInt;
const U: u32 = 0xFFFFFFFF; // UINT32_MAX

struct T {
    pass: usize,
    fail: usize,
}
impl T {
    fn eq(&mut self, got: &BigInt, want: &str, what: &str) {
        let g = got.to_dec();
        if g == want {
            self.pass += 1;
        } else {
            self.fail += 1;
            eprintln!("FAIL {}: got [{}] want [{}]", what, g, want);
        }
    }
    fn eqs(&mut self, got: &str, want: &str, what: &str) {
        if got == want {
            self.pass += 1;
        } else {
            self.fail += 1;
            eprintln!("FAIL {}: got [{}] want [{}]", what, got, want);
        }
    }
    fn none<T>(&mut self, v: Option<T>, what: &str) {
        // domain error signal
        if v.is_none() {
            self.pass += 1;
        } else {
            self.fail += 1;
            eprintln!("FAIL {}: expected None", what);
        }
    }
}
fn p(d: &str) -> BigInt {
    BigInt::parse(d).expect(d)
}
fn one() -> BigInt {
    p("1")
}
fn pow2(k: u32) -> BigInt {
    one().shl(k)
}

fn main() {
    let mut t = T { pass: 0, fail: 0 };
    // A: right shifts by UINT32_MAX (floor semantics).
    t.eq(&p("7").shr(U), "0", "shr U pos");
    t.eq(&p("-7").shr(U), "-1", "shr U neg");
    t.eq(&p("0").shr(U), "0", "shr U zero");
    // B: huge left shifts only observable on zero (no unbounded alloc).
    t.eq(&p("0").shl(U), "0", "shl U zero");
    t.eq(&p("0").shl(100000), "0", "shl 100000 zero");
    t.eq(&p("-0").shl(U), "0", "shl U signed zero");
    t.eqs(&p("-0").to_dec(), "0", "canonical -0 output");
    // C: negative rounding (floor) and carry/borrow chains.
    t.eq(&p("-1").shr(1), "-1", "floor -1>>1");
    t.eq(&p("-3").shr(1), "-2", "floor -3>>1");
    t.eq(&p("-7").shr(2), "-2", "floor -7>>2");
    t.eq(&p("-8").shr(2), "-2", "floor -8>>2 exact");
    // -(2^192-1) >> 64 == -2^128: all-ones carry chain across two words.
    t.eq(
        &p("0").add(&pow2(192)).sub(&one()).neg().shr(64),
        &("-".to_string() + &pow2(128).to_dec()),
        "neg shr carry chain",
    );
    // (2^64-1) + 1 == 2^64: word carry out.
    t.eq(
        &pow2(64).sub(&one()).add(&one()),
        &pow2(64).to_dec(),
        "add word carry",
    );
    // ~(2^64-1) == -2^64: bit_not magnitude carry into a new word.
    t.eq(
        &pow2(64).sub(&one()).bit_not(),
        &("-".to_string() + &pow2(64).to_dec()),
        "bit_not carry",
    );
    // 2^64 - (2^64-1) == 1: borrow across words.
    t.eq(&pow2(64).sub(&pow2(64).sub(&one())), "1", "sub borrow");
    // D: domain errors and the factorial bound (limit 10000).
    t.none(p("7").rootrem(0), "rootrem degree 0");
    t.none(p("-7").rootrem(2), "rootrem even degree of negative");
    t.none(p("-7").sqrtrem(), "sqrtrem of negative");
    t.none(p("7").divrem(&p("0")), "divrem by zero");
    t.none(BigInt::factorial(10001), "factorial 10001");
    if BigInt::factorial(10000).is_some() {
        t.pass += 1;
    } else {
        t.fail += 1;
        eprintln!("FAIL factorial 10000");
    }
    // E: odd/even huge root degrees on small magnitudes.
    match p("7").rootrem(U) {
        Some((r, m)) => {
            t.eq(&r, "1", "root U 7q");
            t.eq(&m, "6", "root U 7r");
        }
        None => {
            t.fail += 2;
            eprintln!("FAIL root U 7: None");
        }
    }
    match p("-7").rootrem(U) {
        Some((r, m)) => {
            t.eq(&r, "-1", "root U -7q");
            t.eq(&m, "-6", "root U -7r");
        }
        None => {
            t.fail += 2;
            eprintln!("FAIL root U -7: None");
        }
    }
    t.none(p("-7").rootrem(U - 1), "rootrem U-1 (even) of negative");
    match p("7").rootrem(30) {
        Some((r, m)) => {
            t.eq(&r, "1", "root 30 7q");
            t.eq(&m, "6", "root 30 7r");
        }
        None => {
            t.fail += 2;
            eprintln!("FAIL root 30 7: None");
        }
    }
    match p("7").rootrem(31) {
        Some((r, m)) => {
            t.eq(&r, "1", "root 31 7q");
            t.eq(&m, "6", "root 31 7r");
        }
        None => {
            t.fail += 2;
            eprintln!("FAIL root 31 7: None");
        }
    }
    match p("1").rootrem(U) {
        Some((r, m)) => {
            t.eq(&r, "1", "root U 1q");
            t.eq(&m, "0", "root U 1r");
        }
        None => {
            t.fail += 2;
            eprintln!("FAIL root U 1: None");
        }
    }
    match p("0").rootrem(U) {
        Some((r, m)) => {
            t.eq(&r, "0", "root U 0q");
            t.eq(&m, "0", "root U 0r");
        }
        None => {
            t.fail += 2;
            eprintln!("FAIL root U 0: None");
        }
    }
    // F: binomial with UINT32_MAX n and k = 0,1,2, plus symmetry, k>n.
    t.eq(&BigInt::binomial(U, 0), "1", "binom U 0");
    t.eq(&BigInt::binomial(U, 1), "4294967295", "binom U 1");
    t.eq(&BigInt::binomial(U, 2), "9223372030412324865", "binom U 2");
    t.eq(&BigInt::binomial(1000, 2), "499500", "binom 1000 2");
    t.eqs(
        &BigInt::binomial(1000, 998).to_dec(),
        &BigInt::binomial(1000, 2).to_dec(),
        "binom 1000 sym",
    );
    t.eq(&BigInt::binomial(100, 3), "161700", "binom 100 3");
    t.eqs(
        &BigInt::binomial(100, 97).to_dec(),
        &BigInt::binomial(100, 3).to_dec(),
        "binom 100 sym",
    );
    t.eq(&BigInt::binomial(10, U), "0", "binom k>n");
    t.eq(&BigInt::binomial(U, U - 0), "1", "binom symmetric U-0");
    t.eq(
        &BigInt::binomial(U, U - 1),
        "4294967295",
        "binom symmetric U-1",
    );
    t.eq(
        &BigInt::binomial(U, U - 2),
        "9223372030412324865",
        "binom symmetric U-2",
    );
    // G: signed zero and huge exponents only on unit/zero bases.
    t.eq(&p("0").pow(U), "0", "pow U zero");
    t.eq(&p("0").pow(0), "1", "pow 0 zero^0");
    t.eq(&p("1").pow(U), "1", "pow U one");
    t.eq(&p("-1").pow(U), "-1", "pow U neg one odd");
    t.eq(&p("-1").pow(U - 1), "1", "pow U-1 neg one even");
    t.eq(&p("-1").pow(0), "1", "pow 0 neg one");
    t.eq(&p("-0").pow(U), "0", "pow U signed zero");
    println!("bounds.rs: pass={} fail={}", t.pass, t.fail);
    if t.fail != 0 {
        std::process::exit(1);
    }
}
