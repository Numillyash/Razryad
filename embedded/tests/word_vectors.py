"""RZ-Q180: deterministic small-width limb-operations input vectors.

cases(width) is a generator yielding tuples (n, a, b, shift) of
Python ints for width in (8, 16, 32):
  n     - operand size in limbs, 1..32,
  a, b  - unsigned operands, 0 <= a, b < 2^(n*width),
  shift - shift amount, 0 <= shift <= n*width + 1 (word
          boundaries n*width and n*width+1 included),
with b == 0 (zero divisor) included.

Exactly 6000 cases per width, all n in 1..32 present. Deterministic
(seed 180 + width, private Random instance); stdlib only, no CLI.
"""
import random

WIDTHS = (8, 16, 32)
N_MAX = 32
PER_WIDTH = 6000
SEED = 180


def cases(width):
    if width not in WIDTHS:
        raise ValueError(f"width must be one of {WIDTHS}, got {width!r}")
    rng = random.Random(SEED + width)

    def limb_pat(n):
        # Alternating high/low limb pattern, normalized to n limbs.
        hi = (1 << width) - 1
        lo = hi >> 1
        v = 0
        for i in range(n):
            v |= (hi if i % 2 == 0 else lo) << (width * i)
        return v

    def shifts(n, total):
        # All shifts 0..total, word boundaries (width limbs and the
        # limb past the top) included.
        return list(range(total + 1))

    out = []
    for n in range(1, N_MAX + 1):
        bits = n * width
        limit = (1 << bits) - 1
        per_n = PER_WIDTH // N_MAX          # 187 for 6000/32
        extra = PER_WIDTH - per_n * N_MAX   # 16 leftover cases
        c = []

        def ok(a, b, s):
            return 0 <= a <= limit and 0 <= b <= limit and 0 <= s <= bits + 1

        # --- edges: fixed operand set x small shifts, plus b = 0 ---
        edges = [0, 1, 2, 3, limit, limit - 1, limit // 2,
                 1 << (bits - 1), (1 << width) - 1, limb_pat(n)]
        e_shifts = shifts(n, min(bits + 1, 9))
        i = 0
        while len(c) < per_n - extra and i < len(edges) * len(e_shifts):
            a = edges[i // len(e_shifts)]
            s = e_shifts[i % len(e_shifts)]
            b = 0 if i % 5 == 4 else edges[(i * 7 + 3) % len(edges)]
            if ok(a, b, s):
                c.append((n, a, b, s))
            i += 1

        # --- sparse: 1-2 bit operands, random shifts ---
        while len(c) < 125:
            k1 = rng.randrange(0, bits)
            a = 1 << k1
            if rng.random() < 0.5:
                a |= 1 << rng.randrange(max(k1, 1), bits)
            k2 = rng.randrange(0, bits)
            b = 1 << k2 if rng.random() < 0.7 else 0
            s = rng.randrange(0, bits + 2)
            if ok(a, b, s):
                c.append((n, a, b, s))

        # --- carries: saturation pairs over small shifts ---
        carry_pairs = [(limit, limit), (limit, limit - 1),
                       (limit - 1, limit), (limit, limb_pat(n)),
                       (limb_pat(n), limit), (limit // 2, limit),
                       (1 << (bits - 1), limit)]
        all_shifts = shifts(n, bits + 1)
        # Guarantee both word-boundary shifts per n before cycling.
        for s in (bits, bits + 1):
            if len(c) < per_n:
                c.append((n, limit, limit - 1, s))
        ci = 0
        while len(c) < 150:
            a, b = carry_pairs[ci % len(carry_pairs)]
            s = all_shifts[(ci // len(carry_pairs)) % len(all_shifts)]
            c.append((n, a, b, s))
            ci += 1

        for s in (width-1, width, width+1, bits-1):
            c.append((n, rng.getrandbits(bits), rng.getrandbits(bits), s))
        while len(c) < per_n:
            c.append((n, rng.getrandbits(bits), rng.getrandbits(bits), rng.randrange(bits+2)))
        out.extend(c)

    # Leftover cases to hit exactly PER_WIDTH: spread over n.
    for j in range(extra):
        n = 1 + j % N_MAX
        bits = n * width
        limit = (1 << bits) - 1
        a = rng.getrandbits(bits)
        b = rng.getrandbits(bits) if j % 4 else 0
        s = rng.randrange(0, bits + 2)
        out.append((n, a, b, s))

    return iter(out)


if __name__ == "__main__":
    # Self-check: exact counts, constraint windows, determinism.
    for width in WIDTHS:
        seq = list(cases(width))
        assert len(seq) == PER_WIDTH, (width, len(seq))
        ns = set()
        zero_div = 0
        boundary = 0
        for n, a, b, s in seq:
            assert isinstance(n, int) and 1 <= n <= N_MAX
            assert isinstance(a, int) and isinstance(b, int)
            assert isinstance(s, int)
            assert 0 <= a < (1 << (n * width)), (width, n, "a")
            assert 0 <= b < (1 << (n * width)), (width, n, "b")
            assert 0 <= s <= n * width + 1, (width, n, "shift")
            zero_div += b == 0
            boundary += s in (n * width, n * width + 1)
            ns.add(n)
        assert ns == set(range(1, N_MAX + 1)), (width, sorted(ns))
        assert zero_div > 0 and boundary > 0
        assert list(cases(width)) == seq, (width, "not deterministic")
        print(f"word_vectors.py width={width}: {len(seq)} cases, "
              f"n=1..{N_MAX}, zero-divisor={zero_div}, "
              f"boundary-shifts={boundary}")
    print("word_vectors.py OK")