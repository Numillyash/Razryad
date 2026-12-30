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
    assert!(BigUint::zero().sub(x.magnitude()).is_none());
    assert!(BigUint::factorial(10001).is_none());
}
