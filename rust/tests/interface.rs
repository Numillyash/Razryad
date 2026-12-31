use razryad::{BigInt, BigUint};

#[test]
fn canonical_and_checked() {
    let zero = BigInt::parse("-000").unwrap();
    assert!(zero == BigInt::zero() && zero.sign() == 1);
    assert_eq!(BigUint::from_words(vec![1, 0, 0]).words(), &[1]);
    assert!(BigInt::parse("").is_none() && BigInt::parse(" 1").is_none());
    let x = BigInt::parse("-17").unwrap();
    assert!(x.divrem(&zero).is_none());
    assert!(x.sqrtrem().is_none());
    assert!(x.rootrem(0).is_none() && x.rootrem(4).is_none());
    assert_eq!(x.shr(u32::MAX).to_dec(), "-1");
    assert!(x.neg().shr(u32::MAX).is_zero());
    assert_eq!(x.rootrem(u32::MAX).unwrap().1.to_dec(), "-16");
    assert!(x.bit_xor(&x) == zero);
    assert!(BigUint::zero().sub(x.magnitude()).is_none());
    assert!(BigUint::factorial(10001).is_none());
}

#[test]
fn binary_buffers() {
    for text in ["0", "-1", "256", "-18446744073709551616"] {
        let v = BigInt::parse(text).unwrap();
        let mut bytes = v.to_bytes();
        assert_eq!(bytes.len(), v.byte_len());
        assert!(BigInt::from_bytes(&bytes).as_ref() == Some(&v));
        let saved = bytes.clone();
        let short = bytes.len() - 1;
        assert_eq!(v.write_bytes(&mut bytes[..short]), None);
        assert_eq!(bytes, saved);
    }
}
