"""Independent W64 vectors for raw.cpp and raw.rs."""
import math
import struct

MASK64 = (1 << 64) - 1
OPS = ["mul", "square", "divrem", "sqrtrem", "gcd", "gcd_bin", "gcd_leh"]
OP_CODES = {name: i for i, name in enumerate(OPS)}

BORDER_EXP = [1, 2, 3, 7, 8, 15, 16, 31, 32, 33, 63, 64, 65, 95, 96, 127,
              128, 191, 192, 255, 256, 383, 384, 511, 512, 1023, 1024,
              2047, 2048, 4095, 4096, 8191, 8192, 16383, 16384, 32767, 32768]
KARAT_GATES = [47, 48, 49, 63, 64, 65, 95, 96, 97, 128, 255, 256, 257,
               511, 512]
LEH_K = [0, 1, 29, 30, 31, 32, 33, 62, 63, 64, 65, 127, 128]


def words_of(v: int):
    if v == 0:
        return []
    out = []
    while v:
        out.append(v & MASK64)
        v >>= 64
    return out


def int_of(ws):
    v = 0
    for w in reversed(ws):
        v = (v << 64) | w
    return v


def rand_words(rng, n, kind="rand"):
    if kind == "max":
        return [MASK64] * n
    if kind == "one":
        return [0] * (n - 1) + [1]
    if kind == "top1":
        return [0] * (n - 1) + [1 << 63]
    if kind == "sparse":
        ws = [0] * n
        bits = n * 64
        for p in rng.sample(range(bits), min(rng.randint(1, 8), bits)):
            ws[p >> 6] |= 1 << (p & 63)
        return ws
    ws = [rng.getrandbits(64) for _ in range(n)]
    ws[-1] |= 1 << 63  # canonical: top bit set, exact word count
    return ws


def pick_size(rng):
    r = rng.random()
    if r < 0.62:
        return 1 + rng.randrange(16)          # 1..16 words
    if r < 0.80:
        return 17 + rng.randrange(112)        # 17..128 words
    return 129 + rng.randrange(384)           # 129..512 words


def gen_case(rng, idx):
    """Return (tag, la, lb, A_words, B_words, ops_to_check)."""
    roll = rng.random()
    if roll < 0.08:
        # Border values around word and algorithm gates.
        tag = "border"
        k = rng.choice(BORDER_EXP)
        base = [0, 1, 2, (1 << k) - 1, 1 << k, (1 << k) + 1]
        a = rng.choice(base)
        k2 = rng.choice(BORDER_EXP)
        b = rng.choice([0, 1, 2, (1 << k2) - 1, 1 << k2, (1 << k2) + 1])
        if rng.randrange(4) == 0:
            n = rng.choice(KARAT_GATES)
            a = (1 << (64 * n)) - 1
            b = rng.choice([a, a - 1, (1 << (64 * n - 1)) | rng.getrandbits(64 * n - 1)])
        elif rng.randrange(3) == 0:
            n = rng.choice([8, 16, 32, 64, 128, 256, 512])
            a = rng.getrandbits(64 * n)
            b = (1 << (64 * n)) - 1 if rng.randrange(2) else rng.getrandbits(64 * n)
        la, lb = len(words_of(a)) or 1, len(words_of(b)) or 1
        ops = list(range(7))
        if b == 0:
            ops.remove(OP_CODES["divrem"])  # counted as a skip, not silent
        return tag, la, lb, words_of(a), words_of(b), ops
    if roll < 0.14:
        # Carry extremes: maximal/minimal top words, borrow chains.
        tag = "carry"
        n = pick_size(rng)
        kind_a = rng.choice(["max", "top1", "rand"])
        kind_b = rng.choice(["max", "top1", "one", "rand"])
        a = rand_words(rng, n, kind_a)
        m = pick_size(rng) if rng.random() < 0.5 else n
        b = rand_words(rng, m, kind_b)
        if b[-1] == 0:
            b[-1] = 1
        return tag, len(a), len(b), a, b, list(range(7))
    if roll < 0.20:
        # Sparse operands: a few bits across up to 512 words.
        tag = "sparse"
        n = 1 + rng.randrange(512)
        m = 1 + rng.randrange(512)
        a = rand_words(rng, n, "sparse")
        b = rand_words(rng, m, "sparse")
        if not any(b):
            b[0] = 1
        return tag, n, m, a, b, list(range(7))
    if roll < 0.26:
        # Lehmer adversarial pairs (equal prefixes, near-cancellation,
        # word-boundary quotients), after the check_gcd.py staging.
        tag = "lehmer"
        n = rng.choice([3, 4, 5, 8, 16, 32, 64, 128])
        B = 1 << (64 * n)
        k = rng.choice(LEH_K)
        v = (B >> k) - 1
        d = rng.choice([-1, 0, 1])
        style = rng.randrange(3)
        if style == 0:
            a, b = B - 1, v + d
        elif style == 1:
            high = (B >> 1) | rng.getrandbits(64 * n - 1)
            mask = (B >> 64) - 1
            low = rng.getrandbits(64 * n - 64) if n > 1 else 0
            a, b = high, ((high & ~mask) | low) if rng.randrange(2) else low
        else:
            a, b = v + d, B - 1
        if a == 0:
            a = 1
        if b == 0:
            b = 1
        return tag, len(words_of(a)) or 1, len(words_of(b)) or 1, \
            words_of(a), words_of(b), list(range(7))
    # General random pair; ~10% of all cases are unbalanced overall
    # (the border/carry/lehmer classes add more).
    tag = "random"
    la = pick_size(rng)
    unbalanced = rng.random() < 0.06
    if unbalanced:
        tag = "unbalanced"
        if rng.randrange(2):
            lb = max(1, la // rng.choice([4, 8, 16, 64]))
        else:
            la, lb = rng.choice([1, 2, 4]), min(512, la * rng.choice([4, 8, 16]))
    else:
        lb = pick_size(rng)
    a = rng.getrandbits(64 * la)
    b = rng.getrandbits(64 * lb)
    if rng.randrange(20) == 0:
        a = 0
    if rng.randrange(20) == 0:
        b = 0
    wa = words_of(a) or [0]
    wb = words_of(b) or [0]
    ops = list(range(7))
    if b == 0:
        ops.remove(OP_CODES["divrem"])
    return tag, len(wa), len(wb), wa, wb, ops


def expected_for(op, a, b):
    if op == "mul":
        return (a * b, None)
    if op == "square":
        return (a * a, None)
    if op == "divrem":
        q, r = divmod(a, b)
        return (q, r)
    if op == "sqrtrem":
        s = math.isqrt(a)
        return (s, a - s * s)
    g = math.gcd(a, b)
    return (g, None)


def record_write(f, op, wa, wb):
    if op in (1, 3):  # square/sqrtrem: driver consumes A only
        wb = []
    f.extend(struct.pack("<BII", op, len(wa), len(wb)))
    if wa:
        f.extend(struct.pack("<%dQ" % len(wa), *wa))
    if wb:
        f.extend(struct.pack("<%dQ" % len(wb), *wb))
