"""RZ-Q179: deterministic input vectors for the W64 arena divider.

cases() is a generator yielding tuples (n, a, b) of Python ints:
  n - divisor size in W64 words from SIZES,
  b - normalized divisor of exactly n words, top bit set
      (2^(64*n-1) <= b < 2^(64*n)),
  a - unsigned dividend, 0 <= a < 2^(128*n).

Per size the categories are: random, saturation (dividend at the
2^(128n) bound, divisors at both normalization extremes), sparse
(single/few-bit operands), carries (exact multiples +-1, borrow
chains from all-ones quotients, alternating word patterns) and
zeros (a = 0, zero high half, high-half-only multiples of B).
Sizes n <= 3 additionally probe the Knuth-leaf boundary.

Sizes are interleaved round-robin so consecutive vectors alternate
shapes. Deterministic (seed 179, private Random instance); 600-1200
cases total. Stdlib only, no CLI, no dependencies.
"""
import random

SIZES = [1, 2, 3, 23, 24, 25, 32, 64, 127, 128, 129, 130, 192,
         256, 258, 512, 1024]
SEED = 179


def cases():
    rng = random.Random(SEED)
    per_size = []
    for n in SIZES:
        nb = 64 * n            # divisor bits
        na = 2 * nb            # dividend bit bound (2n words)
        B = 1 << nb            # 2^(64n)
        full = (1 << na) - 1   # largest allowed dividend
        c = []

        def norm_b():
            # Exactly n words, top bit set.
            return (1 << (nb - 1)) | rng.getrandbits(nb - 1)

        # Random dividends over random normalized divisors.
        for _ in range(12):
            c.append((n, rng.getrandbits(na), norm_b()))

        # Saturation: dividend at/near the 2^(128n) bound; divisors at
        # both normalization extremes (all-ones max, 2^(64n-1) min).
        b_hi = (1 << nb) - 1
        b_lo = 1 << (nb - 1)
        for k in (0, 1, 2, rng.getrandbits(nb), B // 3, (1 << 40) + 7):
            a = full - k
            c.append((n, a, b_hi))
            c.append((n, a - k if a >= k else 0, b_lo))

        # Sparse: few-bit dividends and divisors (zero-skip stress).
        for _ in range(3):
            k1 = rng.randrange(0, na)
            k2 = rng.randrange(0, nb - 1)
            a = (1 << k1) | (1 << rng.randrange(max(k1, 1), na))
            c.append((n, a, (1 << (nb - 1)) | (1 << k2)))
        for _ in range(3):
            c.append((n, full - rng.getrandbits(nb),
                      (1 << (nb - 1)) | (1 << rng.randrange(1, nb - 1))))

        # Carries: exact multiples +-1 (r = 0 and r = b-1 borrow
        # chains), all-ones quotient borrow across full width, and
        # alternating 0xAAAA... word patterns on both sides.
        for _ in range(4):
            b = norm_b()
            q = rng.getrandbits(nb) | (1 << (nb - 1))
            a = min(q * b, full)
            for d in (-1, 0, 1):
                c.append((n, min(max(a + d, 0), full), b))
        b = norm_b()
        a = min(((1 << nb) - 1) * b, full)
        c.append((n, a - 1 if a >= 1 else 0, b))
        pat = 0xAAAAAAAAAAAAAAAA
        a = 0
        for i in range(0, na, 64):
            a |= pat << i
        a &= full
        b = 0
        for i in range(0, nb - 1, 64):
            b |= pat << i
        b |= 1 << (nb - 1)  # keep normalization
        c.append((n, a, b))
        c.append((n, full, b))

        # Zeros: zero dividend, zero high half, high-half multiples.
        c.append((n, 0, norm_b()))
        c.append((n, rng.getrandbits(nb), norm_b()))
        c.append((n, min(rng.getrandbits(nb) * B, full), norm_b()))
        c.append((n, full & ~(B - 1), norm_b()))

        if n <= 3:
            # Knuth-leaf boundary: tiny divisors, dividend spanning
            # both words and the normalization extremes.
            for b in (b_lo, b_hi, (1 << (nb - 1)) | 1):
                for a in (0, 1, full, b - 1, min(2 * b, full),
                          min(2 * b + 1, full)):
                    c.append((n, a, b))
        per_size.append(c)

    # Interleave sizes round-robin so consecutive vectors alternate
    # shapes.
    out = []
    for i in range(max(len(c) for c in per_size)):
        for c in per_size:
            if i < len(c):
                out.append(c[i])
    return iter(out)


if __name__ == "__main__":
    # Self-check: constraints, determinism, count window.
    seq = list(cases())
    assert 600 <= len(seq) <= 1200, len(seq)
    seen = set()
    for n, a, b in seq:
        assert isinstance(n, int) and n in SIZES
        assert isinstance(a, int) and isinstance(b, int)
        assert 0 <= a < (1 << (128 * n)), (n, "a out of range")
        assert b.bit_length() == 64 * n, (n, "b not n words normalized")
        seen.add(n)
    assert seen == set(SIZES), sorted(set(SIZES) - seen)
    assert list(cases()) == seq, "not deterministic"
    print(f"into_vectors.py OK: {len(seq)} cases, sizes {sorted(seen)}")