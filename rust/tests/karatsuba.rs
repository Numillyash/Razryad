use razryad::{karatsuba::*, BigUint};

#[test]
fn desktop_shapes() {
    for n in 1..=512 {
        let a = BigUint::from_words(vec![u32::MAX; n]);
        let mut words = vec![0; n];
        words[n - 1] = 1;
        let b = BigUint::from_words(words);
        let expected = a.mul(&b);
        assert!(mul32(&a, &b, 16).unwrap() == expected);
        if n % 2 == 0 {
            assert!(mul64(&a, &b, 24).unwrap() == expected);
        } else {
            assert!(mul64(&a, &b, 24).is_none());
        }
    }
    let one = BigUint::from_words(vec![1]);
    let huge = BigUint::from_words(vec![1; 514]);
    for product in [mul32, mul64] {
        assert!(product(&one, &one, 0).is_none());
        assert!(product(&one, &huge, 16).is_none());
        assert!(product(&huge, &huge, 16).is_none());
        assert!(product(&BigUint::zero(), &BigUint::zero(), 16).is_none());
    }
}
