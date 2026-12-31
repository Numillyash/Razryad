"""RZ-Q181: deterministic small-width math-kernel input vectors.

cases(width) is a generator yielding tuples (n, a, b, exponent,
degree, factorial_arg) of Python ints for width in (8, 16, 32):
  n             - operand size in limbs, 1..12,
  a, b          - unsigned operands, 0 <= a, b < 2^(n*width),
  exponent      - power exponent, 0..16,
  degree        - root degree, 0..16,
  factorial_arg - factorial argument, 0..100.

Operand categories per n: zeros (a or b = 0), ones (0/1 operands),
carries (all-ones, limit-1, alternating limb pattern pairs), sparse
(1-2 bit operands), boundary powers (2^k at limb and bit boundaries,
limit, limit-1), perfect powers +-1 (k^degree +- 1 clipped into the
n*width-bit window), and random.

Exponent/degree/factorial coverage: one shared sweep lists every
exponent 0..16, every degree 0..16 and every factorial argument
0..100 exactly once; the sweep is distributed round-robin over the
12 sizes, so each size also carries random operands with its swept
parameters. The union over all n therefore contains every value of
each parameter range for every width.

Exactly 2000 cases per width, all n in 1..12 present. Deterministic
(seed 181 + width, private Random instance); stdlib only, no CLI.
"""
import random

WIDTHS = (8, 16, 32)
N_MAX = 12
PER_WIDTH = 2000
SEED = 181
E_MAX = 16   # exponent and degree range 0..16
F_MAX = 100  # factorial argument range 0..100


def cases(width):
    if width not in WIDTHS:
        raise ValueError(f"width must be one of {WIDTHS}, got {width!r}")
    rng = random.Random(SEED + width)

    def limb_pat(n):
        # Alternating high/low limb pattern, n limbs wide.
        hi = (1 << width) - 1
        lo = hi >> 1
        v = 0
        for i in range(n):
            v |= (hi if i % 2 == 0 else lo) << (width * i)
        return v

    def clip(x, limit):
        return x if 0 <= x <= limit else limit

    # Shared parameter sweep: each exponent, each degree and each
    # factorial argument appears exactly once; (None) marks "draw".
    sweep = ([(e, None, None) for e in range(E_MAX + 1)]
             + [(None, d, None) for d in range(E_MAX + 1)]
             + [(None, None, f) for f in range(F_MAX + 1)])

    out = []
    for n in range(1, N_MAX + 1):
        bits = n * width
        limit = (1 << bits) - 1
        per_n = PER_WIDTH // N_MAX          # 166 for 2000/12
        extra = PER_WIDTH - per_n * N_MAX   # 8 leftover cases
        c = []

        def mk(a, b, e=None, d=None, f=None):
            if e is None:
                e = rng.randrange(0, E_MAX + 1)
            if d is None:
                d = rng.randrange(0, E_MAX + 1)
            if f is None:
                f = rng.randrange(0, F_MAX + 1)
            c.append((n, clip(a, limit), clip(b, limit), e, d, f))

        # --- zeros and ones ---
        for a, b in ((0, 0), (0, 1), (1, 0), (1, 1), (0, limit),
                     (limit, 0), (1, limit), (limit, 1), (2, 0), (0, 2)):
            mk(a, b)

        # --- carries: saturation pairs (limb-ripple add/mul stress) ---
        for a, b in ((limit, limit), (limit, limit - 1),
                     (limit - 1, limit), (limit, limb_pat(n)),
                     (limb_pat(n), limit), (limit // 2, limit),
                     (1 << (bits - 1), limit), (limb_pat(n), limb_pat(n))):
            mk(a, b)

        # --- sparse: 1-2 bit operands ---
        for _ in range(8):
            k1 = rng.randrange(0, bits)
            a = 1 << k1
            if rng.random() < 0.5:
                a |= 1 << rng.randrange(max(k1, 1), bits)
            b = 1 << rng.randrange(0, bits) if rng.random() < 0.7 else 0
            mk(a, b)

        # --- boundary powers: 2^k at limb/bit boundaries, edges ---
        for k in (0, width - 1, width, width + 1, bits - 1, bits // 2):
            mk(clip(1 << k, limit), clip(1 << ((k + 1) % bits), limit))
        for a in (limit, limit - 1, limit // 2, 1 << (bits - 1),
                  (1 << width) - 1):
            mk(a, a)

        # --- perfect powers +-1: k^degree +- 1 inside the window ---
        for _ in range(7):
            d = rng.randrange(2, min(bits, E_MAX + 1))
            k = rng.randrange(2, (1 << max(2, bits // d)))
            while k ** d > limit:
                k -= 1
            base = k ** d
            for delta in (-1, 0, 1):
                mk(base + delta, k, d=d)
            mk(k, base, e=d)

        # --- this n's slice of the shared sweep (round-robin) ---
        my_sweep = [s for j, s in enumerate(sweep) if j % N_MAX == n - 1]

        # --- random fill up to the slice, then the swept entries ---
        while len(c) < per_n - len(my_sweep):
            mk(rng.getrandbits(bits),
               rng.getrandbits(bits) if rng.random() < 0.85 else 0)
        for e, d, f in my_sweep:
            mk(rng.getrandbits(bits),
               rng.getrandbits(bits) if rng.random() < 0.85 else 0,
               e, d, f)
        out.extend(c)

    # Leftover cases to hit exactly PER_WIDTH, spread over n.
    for j in range(extra):
        n = 1 + j % N_MAX
        bits = n * width
        limit = (1 << bits) - 1
        out.append((n, rng.getrandbits(bits), rng.getrandbits(bits),
                    rng.randrange(0, E_MAX + 1),
                    rng.randrange(0, E_MAX + 1),
                    rng.randrange(0, F_MAX + 1)))

    return iter(out)


if __name__ == "__main__":
    # Self-check: exact counts, constraint windows, full parameter
    # coverage, determinism.
    for width in WIDTHS:
        seq = list(cases(width))
        assert len(seq) == PER_WIDTH, (width, len(seq))
        ns = set()
        es, ds, fs = set(), set(), set()
        zeros = ones = 0
        for n, a, b, e, d, f in seq:
            assert isinstance(n, int) and 1 <= n <= N_MAX
            assert all(isinstance(x, int) for x in (a, b, e, d, f))
            assert 0 <= a < (1 << (n * width)), (width, n, "a")
            assert 0 <= b < (1 << (n * width)), (width, n, "b")
            assert 0 <= e <= E_MAX and 0 <= d <= E_MAX
            assert 0 <= f <= F_MAX
            ns.add(n)
            es.add(e); ds.add(d); fs.add(f)
            zeros += a == 0 or b == 0
            ones += a in (0, 1) and b in (0, 1)
        assert ns == set(range(1, N_MAX + 1)), (width, sorted(ns))
        assert es == set(range(E_MAX + 1)), (width, "exponent coverage")
        assert ds == set(range(E_MAX + 1)), (width, "degree coverage")
        assert fs == set(range(F_MAX + 1)), (width, "factorial coverage")
        assert zeros > 0 and ones > 0
        assert list(cases(width)) == seq, (width, "not deterministic")
        print(f"math_vectors.py width={width}: {len(seq)} cases, "
              f"n=1..{N_MAX}, zero-op={zeros}, one-op={ones}, "
              f"e/d/f ranges fully covered")
    print("math_vectors.py OK")