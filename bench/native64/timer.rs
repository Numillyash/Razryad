use razryad::{BigInt as I, BigUint as U};
use std::hint::black_box;
use std::io::{self, BufRead};
use std::time::Instant;

struct Pair {
    a: I,
    b: I,
    k: u32,
    l: u32,
    text: String,
}
trait Fmt {
    fn fmt(&self) -> String;
}
macro_rules! display {
    ($t:ty) => {
        impl Fmt for $t {
            fn fmt(&self) -> String {
                self.to_string()
            }
        }
    };
}
display!(I);
display!(String);
display!(i8);
impl Fmt for (I, U) {
    fn fmt(&self) -> String {
        format!("{} {}", self.0, self.1)
    }
}
impl Fmt for (I, I) {
    fn fmt(&self) -> String {
        format!("{} {}", self.0, self.1)
    }
}

fn bench<T: Fmt>(data: &[Pair], repeats: usize, f: impl Fn(&Pair) -> T) {
    let pass = || {
        for p in data {
            black_box(&f(p));
        }
    };
    pass();
    let start = Instant::now();
    for _ in 0..repeats {
        pass();
    }
    println!("{}", start.elapsed().as_nanos());
    for p in data {
        println!("{}", f(p).fmt());
    }
}
fn main() {
    let mut lines = io::stdin().lock().lines();
    while let Some(header) = lines.next() {
        let line = header.unwrap();
        let mut tokens = line.split_whitespace();
        let op = tokens.next().unwrap();
        let count: usize = tokens.next().unwrap().parse().unwrap();
        let reps = tokens.next().unwrap().parse().unwrap();
        let data: Vec<_> = (0..count)
            .map(|_| {
                let line = lines.next().unwrap().unwrap();
                let mut fields = line.split_whitespace();
                let text = fields.next().unwrap().to_string();
                Pair {
                    a: text.parse().unwrap(),
                    b: fields.next().unwrap().parse().unwrap(),
                    k: fields.next().unwrap().parse().unwrap(),
                    l: fields.next().unwrap().parse().unwrap(),
                    text,
                }
            })
            .collect();
        macro_rules! time {
            ($f:expr) => {
                bench(&data, reps, $f)
            };
        }
        match op {
            "add" => time!(|p| p.a.add(&p.b)),
            "sub" => time!(|p| p.a.sub(&p.b)),
            "mul" => time!(|p| p.a.mul(&p.b)),
            "square" => time!(|p| p.a.square()),
            "divrem" => time!(|p| p.a.divrem(&p.b).unwrap()),
            "gcd" => time!(|p| p.a.gcd(&p.b)),
            "lcm" => time!(|p| p.a.lcm(&p.b)),
            "pow" => time!(|p| p.a.pow(p.k)),
            "sqrtrem" => time!(|p| p.a.sqrtrem().unwrap()),
            "rootrem" => time!(|p| p.a.rootrem(p.k).unwrap()),
            "cmp" => time!(|p| p.a.cmp_big(&p.b) as i8),
            "neg" => time!(|p| p.a.neg()),
            "bit_and" => time!(|p| p.a.bit_and(&p.b)),
            "bit_or" => time!(|p| p.a.bit_or(&p.b)),
            "bit_xor" => time!(|p| p.a.bit_xor(&p.b)),
            "bit_not" => time!(|p| p.a.bit_not()),
            "shl" => time!(|p| p.a.shl(p.k)),
            "shr" => time!(|p| p.a.shr(p.k)),
            "factorial" => time!(|p| I::factorial(p.k).unwrap()),
            "fib" => time!(|p| I::fibonacci(p.k)),
            "binom" => time!(|p| I::binomial(p.k, p.l)),
            "parse" => time!(|p| I::parse(&p.text).unwrap()),
            "format" => time!(|p| p.a.to_dec()),
            _ => panic!("invalid op"),
        }
    }
}
