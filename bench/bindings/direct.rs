use razryad::BigInt;
use std::time::Instant;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let y: BigInt = args[1].parse().unwrap();
    let count: usize = args[2].parse().unwrap();
    for _ in 0..12 {
        let mut x = y.clone();
        let start = Instant::now();
        for _ in 0..count {
            x = x.add(&y);
        }
        println!("{} {}", start.elapsed().as_nanos(), x);
    }
}
