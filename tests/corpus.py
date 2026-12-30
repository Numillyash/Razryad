#!/usr/bin/env python3
"""corpus.py - RZ-Q145 long-running differential campaign generator for the
portable/optimized Razryad replay CLIs ("op a [b]" stdin protocol of
replay.cpp, gated at SHA256 7c57758b...a81332e, commit 3ac3c52).

cases(seed, count) is deterministic: the same (seed, count) always yields
the same sequence of exactly `count` (request_str, expected_str) pairs.
Neither string contains a newline; the runner appends them.

Ops (the targeted mix): gcd, lcm, divrem, square, mul, pow, sqrtrem,
rootrem and the bitwise group (and, or, xor, not). Oracles are independent
Python exact integers mirroring Razryad Core semantics verified against
the C++ header:

- divrem is Euclidean: r = a % abs(b) in [0, |b|), q = (a - r) // b with
  the quotient sign following the operand signs (NOT Python floor divmod).
- rootrem truncates odd roots of negatives toward zero; the remainder
  carries the input sign. Degree 1 and zero return (a, 0).
- gcd/lcm are nonnegative; lcm(x, 0) == lcm(0, x) == 0.
- pow: 0^0 == 1, odd exponent of a negative base is negative.
- and/or/xor/not follow Python two's-complement semantics.

Size policy: typical operands are 128..4096 bits; ~5% are large, up to
513 W64 words (32832 bits). Limb-length windows 47..49, 63..65, 95..97,
127..129, 255..257 and 511..513 words are covered by quota, including
skewed pair lengths inside each window. Every request keeps inputs under
11000 decimal digits and outputs under 25000 digits; pow exponents are
chosen so base_bits * e <= 65536 bits (plus |base| <= 1-bit bases at e up
to 10000, the replay POW_MAX), keeping every operation tractable.

Operand strategies: edge carries (word-boundary runs, all-ones, 2^k +/-
delta), near quotients (r in {0, 1, b-1, b//2, small, 2^64-1, 2^64}),
near-cancellation (a - b tiny, shared prefixes), equal prefix pairs,
unbalanced sizes and Fibonacci neighbors (also scaled by 3, as in
check_gcd.py). Domain cases (negative sqrtrem, even root of a negative,
divrem by zero) are avoided: the campaign targets computed results.

No scheduling, no deadlines, no I/O: this module only generates.
Python 3.10 compatible (the 3.11 int-to-str limit is raised when present).
"""
import math
import random
import sys

if hasattr(sys, "set_int_max_str_digits"):
    # 3.11+ caps int-to-decimal conversion; 32832-bit operands are about
    # 9900 digits and products up to about 19800 digits.
    sys.set_int_max_str_digits(200000)

MAX_WORDS = 513          # 32832 bits: the "5% large" ceiling
TYPICAL_MAX_WORDS = 64   # 4096 bits: typical upper end
MAX_INPUT_DIGITS = 11000
MAX_OUTPUT_DIGITS = 25000
POW_MAX = 10000          # replay.cpp exponent_arg bound
POW_RESULT_BITS = 65536  # keeps every pow output far below 25000 digits

# W64 limb-length windows to cover, as word-count triples.
LIMB_WINDOWS = (
    (47, 48, 49),
    (63, 64, 65),
    (95, 96, 97),
    (127, 128, 129),
    (255, 256, 257),
    (511, 512, 513),
)


# ---------------------------------------------------------------- oracles

def _divrem(a, b):
    """Euclidean quotient/remainder (Razryad rule, not floor divmod)."""
    r = a % abs(b)
    return (a - r) // b, r


def _iroot(n, k):
    """Exact floor k-th root of n >= 0 by integer Newton from above."""
    if n < 2:
        return n
    x = 1 << (-(-n.bit_length() // k))  # 2^ceil(bits/k) >= root
    while True:
        y = ((k - 1) * x + n // x ** (k - 1)) // k
        if y >= x:
            return x
        x = y


def _rootrem(a, k):
    """rootrem for k >= 1, not (a < 0 and k even): (root, remainder)."""
    if k == 1 or a == 0:
        return a, 0
    if k == 2:
        s = math.isqrt(a)
        return s, a - s * s
    s = _iroot(abs(a), k)
    if a < 0:
        s = -s
    return s, a - s ** k


def _sqrtrem(a):
    s = math.isqrt(a)
    return s, a - s * s


def _signed(rng, v):
    """Random sign; zero stays positive (Razryad canonical form)."""
    if v and rng.randrange(2):
        return -v
    return v


# ---------------------------------------------------------- operand builds

def _bits_for_words(rng, w):
    """Bit count for a w-word magnitude; the top word stays nonzero so
    the operand occupies exactly w W64 words."""
    if w <= 1:
        return rng.randint(1, 64)
    return rng.randint((w - 1) * 64 + 1, w * 64)


def _edge_value(rng, bits):
    """Edge-carry operand: all-ones, 2^k +/- delta, a random value with a
    boundary-length run of ones injected, or a run of zeros carved out."""
    kind = rng.randrange(6)
    if kind == 0:
        return (1 << bits) - 1
    if kind == 1:
        return (1 << bits) + rng.randint(1, 16)
    if kind == 2:
        return (1 << bits) - rng.randint(1, 16)
    if kind == 3:
        v = rng.getrandbits(bits)
        k = rng.choice((32, 63, 64, 65, 127, 128))
        if k < bits:
            v |= ((1 << k) - 1) << rng.randrange(0, bits - k + 1)
        return v
    if kind == 4:
        v = rng.getrandbits(bits)
        k = rng.choice((32, 63, 64, 65, 127, 128))
        if k < bits:
            v &= ~(((1 << k) - 1) << rng.randrange(0, bits - k + 1))
        return v
    return rng.getrandbits(bits)


def _near_quotient_pair(rng, bits_a, bits_b):
    """(a, b) with a = q*b + r for a structured r (near-quotient divrem)."""
    b = rng.getrandbits(bits_b) | 1
    if bits_a <= bits_b:
        a = rng.getrandbits(bits_a)
    else:
        q = rng.getrandbits(bits_a - bits_b + 1)
        r = rng.choice((0, 1, b - 1, b // 2, rng.getrandbits(8),
                        (1 << 64) - 1, 1 << 64))
        a = q * b + r
        if a.bit_length() > bits_a:
            a = (a & ((1 << bits_a) - 1)) | (1 << (bits_a - 1))
    return a, b


def _equal_prefix_pair(rng, bits):
    """(a, b) sharing a high prefix, differing only in the low half:
    near-cancellation under sub/add, compare ties under gcd."""
    half = max(bits // 2, 1)
    if bits - half >= 1:
        prefix = (rng.getrandbits(bits - half)
                  | (1 << (bits - half - 1))) << half
    else:
        prefix = 1 << half
    a = prefix | rng.getrandbits(half)
    b = prefix | rng.getrandbits(half)
    if rng.randrange(2):
        b = max(b + rng.choice((-2, -1, 0, 1, 2)), 0)
    return a, b


def _fib_pair(rng):
    """Fibonacci neighbors (F(k), F(k+1)); gcd is 1, ratio near golden."""
    k = rng.randint(2, 400)
    a, b = 0, 1
    for _ in range(k):
        a, b = b, a + b
    if rng.randrange(4) == 0:
        a, b = 3 * a, 3 * b  # scaled variant (check_gcd.py style)
    return a, b


def _unbalanced_pair(rng):
    """One large operand, one tiny: exercises gcd/divrem width jumps."""
    big = rng.getrandbits(rng.randint(128, MAX_WORDS * 64)) | 1
    small = rng.choice((0, 1, 2, 3, -1, rng.getrandbits(8) | 1,
                        (1 << 32) - 1, (1 << 64) - 1))
    if rng.randrange(2):
        return small, big
    return big, small


def _pick_words(rng, quota_left):
    """Word-count choice: quota-driven limb windows first, then the 5%
    large class, then typical 1..64 words (half biased to 1..8)."""
    for window in LIMB_WINDOWS:
        if any(quota_left[n] > 0 for n in window):
            n = rng.choice(window)
            quota_left[n] -= 1  # charge the quota before any skew
            n = min(max(n + rng.choice((0, 0, 0, -1, 1)), 1), MAX_WORDS)
            return n
    if rng.random() < 0.05:
        return rng.choice((511, 512, 513, 255, 256, 257,
                           rng.randint(1, MAX_WORDS)))
    if rng.randrange(2):
        return rng.randint(1, 8)
    return rng.randint(2, TYPICAL_MAX_WORDS)


# ------------------------------------------------------------------ cases

def cases(seed, count):
    """Deterministically yield exactly `count` (request_str, expected_str)
    pairs for the replay protocol. No newlines in either string."""
    rng = random.Random(seed)
    # Per-word quotas so every listed limb length appears even for small
    # counts; the skew inside a window may shift a pick to a neighbor.
    quota_left = {}
    for window in LIMB_WINDOWS:
        for n in window:
            quota_left[n] = count // (len(LIMB_WINDOWS) * 12) + 1

    for _ in range(count):
        # Strategy pick: Fibonacci, equal prefix, unbalanced, then the
        # size-driven families below.
        strat = rng.randrange(10)
        if strat == 0:
            a, b = _fib_pair(rng)
        elif strat == 1:
            a, b = _equal_prefix_pair(rng, rng.randint(128, 4096))
        elif strat == 2:
            a, b = _unbalanced_pair(rng)
        else:
            na = _pick_words(rng, quota_left)
            nb = _pick_words(rng, quota_left)
            if rng.randrange(2):
                nb = max(min(nb + rng.choice((-1, 1)), MAX_WORDS), 1)
            ba = _bits_for_words(rng, na)
            bb = _bits_for_words(rng, nb)
            if strat == 3:
                a = _edge_value(rng, ba)
                b = _edge_value(rng, bb)
            elif strat == 4:
                a, b = _near_quotient_pair(rng, ba, bb)
            elif strat == 5:
                a, b = _equal_prefix_pair(rng, max(ba, bb))
            else:
                a = rng.getrandbits(ba)
                b = rng.getrandbits(bb)
        # Signed variants for the binary-op families.
        a = _signed(rng, a)
        b = _signed(rng, b)

        op = rng.randrange(10)
        if op == 0:
            yield ("gcd %d %d" % (a, b), str(math.gcd(a, b)))
        elif op == 1:
            yield ("lcm %d %d" % (a, b), str(math.lcm(a, b)))
        elif op == 2:
            if b == 0:
                b = 1  # division by zero is domain; keep the case valid
            q, r = _divrem(a, b)
            yield ("divrem %d %d" % (a, b), "%d %d" % (q, r))
        elif op == 3:
            yield ("square %d" % a, str(a * a))
        elif op == 4:
            yield ("mul %d %d" % (a, b), str(a * b))
        elif op == 5:
            # pow: keep base_bits * e <= 65536 bits; |base| <= 1-bit
            # bases may use the full exponent range (0^e, 1^e, (-1)^e).
            bl = a.bit_length()
            if bl <= 2:
                e = rng.randint(0, POW_MAX)
            else:
                e = rng.randint(0, min(POW_MAX, POW_RESULT_BITS // bl))
                if e == 0 and rng.randrange(2):
                    # Re-draw nonzero, still bounded by the result size.
                    e = rng.randint(1, max(1, min(3, POW_RESULT_BITS // bl)))
            yield ("pow %d %d" % (a, e), str(a ** e))
        elif op == 6:
            if a < 0:
                a = -a  # sqrtrem of a negative is domain; keep it valid
            if rng.randrange(3) == 0:
                s = _iroot(a, 2)
                opts = (0, 1, 2 * s) + ((-1,) if s >= 1 else ())
                a = s * s + rng.choice(opts)  # near a perfect square
            s, r = _sqrtrem(a)
            yield ("sqrtrem %d" % a, "%d %d" % (s, r))
        elif op == 7:
            k = rng.choice((1, 2, 3, 4, 5, 7, 8, 16, 32, 100, 9999,
                            POW_MAX))
            if k == 1:
                r, rem = a, 0
            else:
                if a < 0 and k % 2 == 0:
                    a = -a  # even root of a negative is domain
                if rng.randrange(3) == 0 and a:
                    neg = a < 0
                    s = _iroot(abs(a), k)
                    mag = s ** k + rng.choice((-1, 0, 1))
                    a = -(mag if mag >= 0 else -mag) if neg else mag
                r, rem = _rootrem(a, k)
            yield ("rootrem %d %d" % (a, k), "%d %d" % (r, rem))
        elif op == 8:
            name, f = rng.choice((
                ("and", lambda x, y: x & y),
                ("or", lambda x, y: x | y),
                ("xor", lambda x, y: x ^ y),
            ))
            yield ("%s %d %d" % (name, a, b), str(f(a, b)))
        else:
            yield ("not %d" % a, str(~a))


# --------------------------------------------------------------- self test

def _self_test():
    """Invariant self-check over several seeds: exact counts,
    determinism, no newlines, digit bounds and oracle re-verification."""
    seeds = (0, 1, 143, 145, 2**31 - 1)
    for seed in seeds:
        count = 400
        got = list(cases(seed, count))
        assert len(got) == count, "count mismatch for seed %d" % seed
        assert got == list(cases(seed, count)), \
            "non-deterministic for seed %d" % seed
        for i, (req, exp) in enumerate(got):
            assert "\n" not in req and "\r" not in req, "newline in request"
            assert "\n" not in exp and "\r" not in exp, "newline in expected"
            assert exp and not exp.startswith("-0"), "bad expected %r" % exp
            toks = req.split()
            op = toks[0]
            assert len(toks) in (2, 3), "bad token count: %r" % req
            for t in toks[1:]:
                assert len(t) < MAX_INPUT_DIGITS, "input digit bound"
            assert len(exp) < MAX_OUTPUT_DIGITS, "output digit bound"
            a = int(toks[1])
            # Independent re-verification of a sample of cases.
            if i % 7:
                continue
            if op == "gcd":
                assert exp == str(math.gcd(a, int(toks[2])))
            elif op == "lcm":
                assert exp == str(math.lcm(a, int(toks[2])))
            elif op == "mul":
                assert exp == str(a * int(toks[2]))
            elif op == "square":
                assert exp == str(a * a)
            elif op == "pow":
                e = int(toks[2])
                assert 0 <= e <= POW_MAX
                assert exp == str(a ** e)
                assert a.bit_length() * max(e, 1) <= POW_RESULT_BITS + 1
            elif op == "not":
                assert exp == str(~a)
            elif op in ("and", "or", "xor"):
                f = {"and": lambda x, y: x & y,
                     "or": lambda x, y: x | y,
                     "xor": lambda x, y: x ^ y}[op]
                assert exp == str(f(a, int(toks[2])))
            elif op == "divrem":
                b = int(toks[2])
                assert b != 0
                r = a % abs(b)
                assert exp == "%d %d" % ((a - r) // b, r)
                assert 0 <= r < abs(b), "Euclidean remainder range"
            elif op == "sqrtrem":
                assert a >= 0
                s = math.isqrt(a)
                assert exp == "%d %d" % (s, a - s * s)
                assert 0 <= a - s * s <= 2 * s, "sqrt remainder range"
            elif op == "rootrem":
                k = int(toks[2])
                assert 1 <= k <= POW_MAX
                assert not (a < 0 and k % 2 == 0), "domain case leaked"
                s, rem = _rootrem(a, k)
                assert exp == "%d %d" % (s, rem)
                assert s ** k + rem == a, "root identity"
                assert rem == 0 or (rem > 0) == (a > 0), "rem sign"
                assert abs(rem) < (abs(s) + 1) ** k - abs(s) ** k \
                    or k == 1, "root remainder size"
    print("corpus self-test OK: seeds %s, %d cases each" % (seeds, 400))


if __name__ == "__main__":
    _self_test()
