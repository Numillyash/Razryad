//! Trusted batch test protocol; not a public binary format.
use razryad::{BigInt, BigUint};
use std::io::{self, Read, Write};

fn word_count(input: &mut impl Read) -> usize {
    let mut buf = [0; 4];
    input.read_exact(&mut buf).unwrap();
    let n = u32::from_le_bytes(buf) as usize;
    assert!(n <= 4096);
    n
}

fn read(input: &mut impl Read, n: usize) -> BigUint {
    BigUint::from_words(
        (0..n)
            .map(|_| {
                let mut buf = [0; 8];
                input.read_exact(&mut buf).unwrap();
                u64::from_le_bytes(buf)
            })
            .collect(),
    )
}

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut tag = [0u8; 1];
    while input.read(&mut tag)? != 0 {
        let na = word_count(&mut input);
        let nb = word_count(&mut input);
        let a = read(&mut input, na);
        let b = read(&mut input, nb);
        let (q, r) = match tag[0] {
            0 => (a.mul(&b), BigUint::zero()),
            1 => (a.square(), BigUint::zero()),
            2 => a.divrem(&b).unwrap(),
            3 => a.sqrtrem(),
            4..=6 => {
                let x = BigInt::from_magnitude(a);
                let y = BigInt::from_magnitude(b);
                let g = match tag[0] {
                    4 => x.gcd(&y),
                    5 => x.gcd_binary(&y),
                    _ => x.gcd_lehmer(&y),
                };
                assert_eq!(g.sign(), 1);
                (g.magnitude().clone(), BigUint::zero())
            }
            _ => panic!("op"),
        };
        output.write_all(&tag)?;
        for v in [&q, &r] {
            output.write_all(&(v.words().len() as u32).to_le_bytes())?;
        }
        for word in q.words().iter().chain(r.words()) {
            output.write_all(&word.to_le_bytes())?;
        }
    }
    output.flush()
}
