#![no_std]
#![deny(unsafe_op_in_unsafe_fn)]
use razryad_fixed::{Error, Fixed};

#[cfg(feature = "wide")]
const N: usize = 128;
#[cfg(not(feature = "wide"))]
const N: usize = 8;
type F = Fixed<N>;

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop()
    }
}

// probe.c supplies disjoint, zero-initialized repr(C) objects.
// SAFETY: this is the unique exercise symbol in the Rust simulator image.
#[unsafe(no_mangle)]
pub extern "C" fn exercise(a: &mut F, b: &mut F, q: &mut F, r: &mut F, w: &[u16; N]) -> u8 {
    if a.load(w, true).is_err() || b.load(&w[..1], false).is_err() {
        return 1;
    }
    if a.mul(b, q, r) != Err(Error::Capacity) || q.words().iter().any(|&v| v != 0) {
        return 2;
    }
    if a.divrem(b, q, r).is_err()
        || !q.negative()
        || r.negative()
        || r.words()[0] != 1
        || r.words()[1..].iter().any(|&v| v != 0)
    {
        return 3;
    }
    if q.mul(b, r, a).is_err() || !r.negative() {
        return 4;
    }
    if r.sub(b, a).is_err() || a.words()[0] != 7 || !a.negative() {
        return 5;
    }
    if a.add(b, q).is_err() || q.compare(r) != core::cmp::Ordering::Equal {
        return 6;
    }
    for i in 0..N {
        if q.words()[i] != w[i] + u16::from(i == 0) {
            return 7;
        }
    }
    #[cfg(not(feature = "wide"))]
    {
        let mut work = [F::zero(), F::zero(), F::zero()];
        if a.load(&w[..1], true).is_err() {
            return 8;
        }
        a.shr(1, q);
        if !q.negative() || q.words()[0] != 2 || b.shl(2, r).is_err() {
            return 8;
        }
        r.gcd(b, q, a);
        if q.words()[0] != 3 {
            return 9;
        }
        if r.lcm(b, q, &mut work).is_err() || q.words()[0] != 12 {
            return 10;
        }
        if b.pow(4, q, &mut work).is_err() || q.words()[0] != 81 {
            return 11;
        }
        if q.rootrem(3, r, a, &mut work).is_err() || r.words()[0] != 4 || a.words()[0] != 17 {
            return 12;
        }
        if r.bit_xor(b, a).is_err()
            || a.words()[0] != 7
            || a.bit_not(q).is_err()
            || !q.negative()
            || q.words()[0] != 8
        {
            return 13;
        }
        if a.bit_and(b, q).is_err()
            || q.words()[0] != 3
            || q.bit_or(r, a).is_err()
            || a.words()[0] != 7
        {
            return 14;
        }
    }
    0
}
