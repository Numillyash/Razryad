//! ABI only. Pointer validity, ownership and argument conventions: ../../razryad.h.
//! The math crate remains safe Rust. Opaque handles are never dereferenced by C.
use razryad::BigInt as N;
use std::{panic::catch_unwind, ptr, slice, str};

const INVALID: i32 = 1;
const DOMAIN: i32 = 2;
const DIV_ZERO: i32 = 3;
const BUFFER: i32 = 4;
const INTERNAL: i32 = 5;

fn guard(f: impl FnOnce() -> Result<(), i32> + std::panic::UnwindSafe) -> i32 {
    match catch_unwind(f) {
        Ok(Ok(())) => 0,
        Ok(Err(code)) => code,
        Err(_) => INTERNAL,
    }
}

#[no_mangle]
pub extern "C" fn razryad_v1_version() -> u32 {
    1
}

/// # Safety
/// text is readable for len bytes, out is a writable slot.
#[no_mangle]
pub unsafe extern "C" fn razryad_v1_parse(text: *const u8, len: usize, out: *mut *mut N) -> i32 {
    guard(|| {
        if text.is_null() || out.is_null() || len == 0 || len > isize::MAX as usize {
            return Err(INVALID);
        }
        let s = str::from_utf8(slice::from_raw_parts(text, len)).map_err(|_| INVALID)?;
        let value = N::parse(s).ok_or(INVALID)?;
        out.write(Box::into_raw(Box::new(value)));
        Ok(())
    })
}

/// # Safety
/// data is readable for len bytes, out is a writable slot.
#[no_mangle]
pub unsafe extern "C" fn razryad_v1_from_bytes(
    data: *const u8,
    len: usize,
    out: *mut *mut N,
) -> i32 {
    guard(|| {
        if data.is_null() || out.is_null() || len == 0 || len > isize::MAX as usize {
            return Err(INVALID);
        }
        let value = N::from_bytes(slice::from_raw_parts(data, len)).ok_or(INVALID)?;
        out.write(Box::into_raw(Box::new(value)));
        Ok(())
    })
}

/// # Safety
/// x is live; len and buf are disjoint, writable for their declared sizes.
#[no_mangle]
pub unsafe extern "C" fn razryad_v1_to_bytes(
    x: *const N,
    buf: *mut u8,
    cap: usize,
    len: *mut usize,
) -> i32 {
    guard(|| {
        if len.is_null() || (buf.is_null() && cap != 0) {
            return Err(INVALID);
        }
        let value = x.as_ref().ok_or(INVALID)?;
        let size = value.byte_len();
        len.write(size);
        if !buf.is_null() {
            if cap < size {
                return Err(BUFFER);
            }
            // The C caller may supply uninitialized storage.
            ptr::write_bytes(buf, 0, size);
            value
                .write_bytes(slice::from_raw_parts_mut(buf, size))
                .ok_or(INTERNAL)?;
        }
        Ok(())
    })
}

fn encoding(mode: u32) -> Result<razryad::Encoding, i32> {
    use razryad::Encoding::*;
    [UnsignedBE, UnsignedLE, SignedBE, SignedLE]
        .get(mode as usize)
        .copied()
        .ok_or(INVALID)
}

/// # Safety
/// data is readable for len bytes; out is a writable slot.
#[no_mangle]
pub unsafe extern "C" fn razryad_v1_decode(
    mode: u32,
    data: *const u8,
    len: usize,
    out: *mut *mut N,
) -> i32 {
    guard(|| {
        if data.is_null() || out.is_null() || len == 0 || len > isize::MAX as usize {
            return Err(INVALID);
        }
        let data = slice::from_raw_parts(data, len);
        let x = if mode == 4 {
            N::from_hex(str::from_utf8(data).map_err(|_| INVALID)?)
        } else {
            N::from_raw(data, encoding(mode)?)
        }
        .ok_or(INVALID)?;
        out.write(Box::into_raw(Box::new(x)));
        Ok(())
    })
}

/// # Safety
/// x is live; buf and len are disjoint writable output regions.
#[no_mangle]
pub unsafe extern "C" fn razryad_v1_encode(
    x: *const N,
    mode: u32,
    width: usize,
    buf: *mut u8,
    cap: usize,
    len: *mut usize,
) -> i32 {
    guard(|| {
        if len.is_null()
            || (buf.is_null() && cap != 0)
            || width > isize::MAX as usize
            || (mode == 4 && width != 0)
        {
            return Err(INVALID);
        }
        let x = x.as_ref().ok_or(INVALID)?;
        let bytes = if mode == 4 {
            x.to_hex().into_bytes()
        } else {
            x.to_raw(encoding(mode)?, None).ok_or(DOMAIN)?
        };
        if width != 0 && width < bytes.len() {
            return Err(DOMAIN);
        }
        let size = width.max(bytes.len());
        len.write(size);
        if buf.is_null() {
            return Ok(());
        }
        if cap < size {
            return Err(BUFFER);
        }
        let pad = size - bytes.len();
        let little = mode & 1 != 0;
        ptr::write_bytes(
            buf.add(if little { bytes.len() } else { 0 }),
            if x.sign() < 0 { 255 } else { 0 },
            pad,
        );
        ptr::copy_nonoverlapping(
            bytes.as_ptr(),
            buf.add(if little { 0 } else { pad }),
            bytes.len(),
        );
        Ok(())
    })
}

/// # Safety
/// x is null or an exclusively owned live handle from this provider.
#[no_mangle]
pub unsafe extern "C" fn razryad_v1_release(x: *mut N) {
    if !x.is_null() {
        drop(Box::from_raw(x));
    }
}

/// # Safety
/// x is live; len and buf are disjoint, writable for their declared sizes.
#[no_mangle]
pub unsafe extern "C" fn razryad_v1_format(
    x: *const N,
    buf: *mut u8,
    cap: usize,
    len: *mut usize,
) -> i32 {
    guard(|| {
        if len.is_null() || (buf.is_null() && cap != 0) {
            return Err(INVALID);
        }
        let s = x.as_ref().ok_or(INVALID)?.to_dec();
        len.write(s.len());
        if buf.is_null() {
            return Ok(());
        }
        if cap < s.len() {
            return Err(BUFFER);
        }
        ptr::copy_nonoverlapping(s.as_ptr(), buf, s.len());
        Ok(())
    })
}

fn small(n: &N) -> Result<u32, i32> {
    if n.sign() < 0 {
        return Err(DOMAIN);
    }
    match n.magnitude().words() {
        [] => Ok(0),
        [x] if *x <= 10000 => Ok(*x as u32),
        _ => Err(DOMAIN),
    }
}

fn compute(op: u32, a: &N, b: &N) -> Result<(N, Option<N>), i32> {
    let x = match op {
        1 => a.add(b),
        2 => a.sub(b),
        3 => a.mul(b),
        4 => {
            let (q, r) = a.divrem(b).ok_or(DIV_ZERO)?;
            return Ok((q, Some(N::from_magnitude(r))));
        }
        5 => a.gcd(b),
        6 => a.lcm(b),
        7 => N::parse(match a.cmp_big(b) {
            std::cmp::Ordering::Less => "-1",
            std::cmp::Ordering::Equal => "0",
            std::cmp::Ordering::Greater => "1",
        })
        .unwrap(),
        8 => a.neg(),
        9 => a.square(),
        10 | 12 => {
            let k = if op == 10 { 2 } else { small(b)? };
            let (r, s) = a.rootrem(k).ok_or(DOMAIN)?;
            return Ok((r, Some(s)));
        }
        11 => a.pow(small(b)?),
        13 => a.bit_and(b),
        14 => a.bit_or(b),
        15 => a.bit_xor(b),
        16 => a.bit_not(),
        17 => a.shl(small(b)?),
        18 => a.shr(small(b)?),
        19 => N::factorial(small(a)?).ok_or(DOMAIN)?,
        20 => N::fibonacci(small(a)?),
        21 => N::binomial(small(a)?, small(b)?),
        _ => return Err(INVALID),
    };
    Ok((x, None))
}

/// # Safety
/// Inputs are borrowed live handles from this provider. Output slots are
/// writable and must not overlap input objects or each other.
#[no_mangle]
pub unsafe extern "C" fn razryad_v1_apply(
    op: u32,
    a: *const N,
    b: *const N,
    out: *mut *mut N,
    second: *mut *mut N,
) -> i32 {
    guard(|| {
        let unary = matches!(op, 8 | 9 | 10 | 16 | 19 | 20);
        let pair = matches!(op, 4 | 10 | 12);
        if out.is_null() || out == second || unary != b.is_null() || pair == second.is_null() {
            return Err(INVALID);
        }
        let a = a.as_ref().ok_or(INVALID)?;
        let (x, y) = compute(op, a, b.as_ref().unwrap_or(a))?;
        let first = Box::new(x);
        let extra = y.map(Box::new);
        out.write(Box::into_raw(first));
        if let Some(y) = extra {
            second.write(Box::into_raw(y));
        }
        Ok(())
    })
}
