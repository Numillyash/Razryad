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
    0
}
