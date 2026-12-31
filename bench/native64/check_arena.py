"""RZ-Q178: normalized, sparse, signed and saturation inputs for W64 arena division.

Usage: python -B check_arena.py REPLAY [REPLAY2 ...]
The arena is shared within a division, not between requests.
"""
import random
import sys
from check_bz import oracle, run_driver

SIZES = [130, 192, 256, 258, 512]  # divisor words (W64); all even, > 128
SEED = 178


def build():
    random.seed(SEED)
    per_size = []

    def add(a, b):
        return (f"divrem {a} {b}", oracle(a, b))

    def signed(x):
        return -x if random.random() < 0.5 else x

    def norm_b(nb):
        return (1 << (nb - 1)) | random.getrandbits(nb - 1)

    for n in SIZES:
        nb = 64 * n             # divisor bits
        na = 2 * nb             # dividend bits (2n words)
        B = 1 << nb             # 2^(64n)
        full = (1 << na) - 1
        c = []

        for _ in range(10):
            c.append(add(signed(random.getrandbits(na)), signed(norm_b(nb))))

        for delta in (1, 2, 3, 1 << 32, (1 << 40) + 7, (1 << nb) // 3):
            b = signed((1 << nb) - delta)
            a = signed(full - random.getrandbits(nb))
            c.append(add(a, b))
            c.append(add(a - 1, b))

        b = signed((1 << (nb - 1)) + 1)
        for j in (1, 2, 3):
            base = j * ((1 << (nb - 1)) + 1) * B
            c.append(add(signed(base + random.getrandbits(nb - 1)), b))
            c.append(add(signed(base - 1), b))

        for _ in range(10):
            b = signed(norm_b(nb))
            q = random.getrandbits(nb) | (1 << (nb - 1))  # a stays < B^2
            a = q * abs(b)
            for d in (-1, 0, 1):
                c.append(add(signed(a + d), b))

        h = nb // 2
        bh = (1 << (h - 1)) | random.getrandbits(h - 1)
        c.append(add(signed(random.getrandbits(na)), signed(bh << h)))
        b = (1 << (nb - 1)) | (1 << random.randrange(1, nb - 1))
        c.append(add(signed(full - random.getrandbits(nb)), signed(b)))
        b = signed(norm_b(nb))
        a = (1 << (na - 1)) | (1 << random.randrange(1, nb - 1))
        c.append(add(signed(a - (1 << random.randrange(0, h))), b))
        b = sum(1 << (nb - 1 - 2 * i) for i in range(nb // 2))
        c.append(add(signed(random.getrandbits(na)), signed(b)))
        c.append(add(signed(full), signed(-b)))
        b = signed(B // 2 + 17)
        ab = abs(b)
        for low in (0, 1, ab - 1, ab, ab + 1, B - 1):
            c.append(add(ab * B + low, b))
        b = signed(norm_b(nb))
        q = (1 << (nb - 1)) | random.getrandbits(nb - 1)
        a = q * abs(b)
        c.append(add(signed(a - 1), b))
        c.append(add(signed(a - (1 << (nb - 1))), -b))

        c.append(add(0, signed(norm_b(nb))))
        per_size.append(c)

    cases = [
        add(0, 0),
        add(7, 0),
        add(-7, 0),
        ("divrem abc 5", "invalid"),
        ("divrem 5 xyz", "invalid"),
        ("divrem 5", "invalid"),
    ]

    for i in range(max(len(c) for c in per_size)):
        for c in per_size:
            if i < len(c):
                cases.append(c[i])

    assert 300 <= len(cases) <= 700, len(cases)
    return cases


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__.strip())
        return 2
    cases = build()
    print(f"cases: {len(cases)} (seed {SEED}, sizes {SIZES} words)")
    total = 0
    for path in args:
        bad = run_driver(path, cases)
        if bad is None:
            return 1
        total += bad
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
