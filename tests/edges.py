"""Signed edge families, error handling and carry chains for replay drivers."""
import argparse
import math
import random
from pathlib import Path
from soak import verify


BOUND_KS = sorted(set(
    list(range(0, 10))
    + [31, 32, 33, 63, 64, 65, 127, 128, 129, 191, 192, 193]
    + [255, 256, 257, 511, 512, 513, 1023, 1024, 1025]
    + [2047, 2048, 2049, 4095, 4096, 4097, 8191, 8192, 8193]))
SMALL_KS = [0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 33, 62, 63, 64, 65, 66,
            127, 128, 129, 192, 200]


def _divrem(a, b):
    """Euclidean divrem (Razryad rule): r = a % abs(b), q = (a-r)//b."""
    r = a % abs(b)
    return (a - r) // b, r


def edge_cases():
    """Deterministic edge families (seed-independent). Yields
    (request, expected) strings; no newlines inside either."""
    out = []

    def add(req, exp):
        out.append((req, exp))

    # -- odd-negative shr rounding through multiple full words --------
    for l in (2, 3, 5, 8, 17, 33, 64, 128):
        for k in (1, 5, 63, 64, 65):
            mag = (((1 << (64 * l + 1)) - 1) << k) | 1
            add("shr %d %d" % (-mag, k), str(-mag >> k))
            add("shr %d %d" % (mag, k), str(mag >> k))
            add("add %d %d" % (-mag, 1), str(-mag + 1))
            add("sub %d %d" % (1, -mag), str(1 + mag))

    # -- expected-error contract ------------------------------------------
    # (listed early: small --count truncations must keep these)
    add("shl 5 -1", "domain")           # negative shift
    add("shr -7 -3", "domain")
    add("shl 5 10001", "domain")        # above POW_MAX
    add("shr 5 99999", "domain")
    add("shl 5 abc", "invalid")         # unparseable shift
    add("shr xyz 3", "invalid")
    add("shl 5", "invalid")             # wrong arity
    add("gcd 5", "invalid")
    add("add 5", "invalid")
    add("not 5 6", "invalid")
    add("cmp 5 6 7", "invalid")
    add("frobnicate 5 6", "invalid")    # unknown op
    add("shl 5 10000", str(5 << 10000))  # boundary: valid
    add("shr -1 10000", str(-1 >> 10000))

    # -- positive/negative 2^k boundaries -----------------------------
    for k in BOUND_KS:
        p = 1 << k
        for s in (1, -1):
            a = s * p
            add("add %d %d" % (a, -a), "0")          # cancellation
            add("sub %d %d" % (a, a), "0")
            add("add %d %d" % (a, 1), str(a + 1))
            add("sub %d %d" % (a, 1), str(a - 1))
            add("not %d" % a, str(~a))
            add("neg %d" % a, str(-a))
            add("and %d %d" % (a, a - 1), str(a & (a - 1)))
            add("or %d %d" % (a, a - 1), str(a | (a - 1)))
            add("xor %d %d" % (a, a - 1), str(a ^ (a - 1)))
            add("gcd %d %d" % (a, a - 1), str(math.gcd(a, a - 1)))
            add("shl %d %d" % (a, 64), str(a << 64))
            add("shr %d %d" % (a, 64), str(a >> 64))
            add("shr %d %d" % (a, k), str(a >> k))
            add("cmp %d %d" % (a, -a), "-1" if s < 0 else "1")
        add("add %d %d" % (p, p), str(2 * p))        # carry wrap
        add("sub %d %d" % (0, p), str(-p))

    # -- zero / canonical-zero probes ----------------------------------
    for tok in ("0", "-0"):
        add("add %s %s" % (tok, tok), "0")
        add("sub %s %s" % (tok, tok), "0")
        add("mul %s %s" % (tok, tok), "0")
        add("gcd %s %s" % (tok, tok), "0")
        add("gcd %s %s" % (tok, "12345678901234567890"),
            "12345678901234567890")
        add("gcd %s %s" % ("-12345678901234567890", tok),
            "12345678901234567890")
        add("shl %s 7" % tok, "0")
        add("shr %s 7" % tok, "0")
        add("shr %s 0" % tok, "0")
        add("not %s" % tok, "-1")
        add("neg %s" % tok, "0")
        add("cmp %s %s" % (tok, "0"), "0")
        add("and %s -1" % tok, "0")
        add("or %s -1" % tok, "-1")
        add("xor %s -1" % tok, "-1")
    add("sub 5 -5", "10")
    add("add -0 -0", "0")

    # -- unequal lengths ------------------------------------------------
    pairs = [(1, (1 << 8192) - 1), ((1 << 63), (1 << 4096) + 1),
             (-1, 1 << 8191), ((1 << 128) - 1, 1 << 129)]
    for a, b in pairs:
        for sa in (1, -1):
            for sb in (1, -1):
                x, y = sa * a, sb * b
                add("add %d %d" % (x, y), str(x + y))
                add("sub %d %d" % (x, y), str(x - y))
                add("sub %d %d" % (y, x), str(y - x))
                add("gcd %d %d" % (x, y), str(math.gcd(x, y)))
                add("and %d %d" % (x, y), str(x & y))
                add("or %d %d" % (x, y), str(x | y))
                add("xor %d %d" % (x, y), str(x ^ y))
                add("cmp %d %d" % (x, y),
                    "-1" if x < y else ("1" if x > y else "0"))

    # -- zero dividend / division errors --------------------------------
    for b in ("1", "-1", str(1 << 64), "12345", "-98765"):
        add("divrem 0 %s" % b, "0 0")
        add("divrem 5 0", "division_by_zero")
        add("divrem -5 0", "division_by_zero")
        add("divrem 0 0", "division_by_zero")
        add("gcd 0 0", "0")

    # -- wrapped borrow / carry chains ----------------------------------
    for n in (1, 2, 3, 7, 17, 33, 64, 128):
        m = (1 << (64 * n)) - 1          # n all-ones words
        p = 1 << (64 * n)                # one past the top word
        add("add %d %d" % (m, 1), str(p))
        add("add %d %d" % (m, m), str(2 * m))
        add("sub %d %d" % (m, 1), str(m - 1))
        add("sub %d %d" % (1, p), str(1 - p))       # borrow wrap
        add("sub %d %d" % (0, p), str(-p))
        add("add %d %d" % (-m, 1), str(-m + 1))
        add("sub %d %d" % (-m, 1), str(-m - 1))
        add("add %d %d" % (m, p), str(m + p))
        add("sub %d %d" % (p, m), "1")
        if n >= 2:
            half = 1 << (64 * (n - 1))
            add("add %d %d" % (m, half), str(m + half))
            add("sub %d %d" % (p, half), str(p - half))

    # -- cancellation ----------------------------------------------------
    for k in SMALL_KS:
        a = (1 << k) + 1
        add("sub %d %d" % (a, a), "0")
        add("add %d %d" % (a, -a), "0")
        add("sub %d %d" % (-a, -a), "0")
        add("add %d %d" % (-a, a), "0")
        add("sub %d %d" % (a, a + 1), "-1")
        add("sub %d %d" % (a + 1, a), "1")
        add("sub %d %d" % (a, 1 - a), str(2 * a - 1))
        add("add %d %d" % (a, 1 - a), "1")

    # -- gcd structure ---------------------------------------------------
    for m, n in ((2, 3), (4, 6), (6, 4), (12, 18), (7, 13), (64, 96),
                 (127, 64), (128, 192)):
        a = (1 << m) - 1
        b = (1 << n) - 1
        add("gcd %d %d" % (a, b), str(math.gcd(a, b)))
        add("gcd %d %d" % (-a, b), str(math.gcd(a, b)))
        add("gcd %d %d" % (a, -b), str(math.gcd(a, b)))
        add("gcd %d %d" % (a, a), str(a))
        add("gcd %d %d" % (a, -a), str(a))
        p = 1 << m
        add("gcd %d %d" % (p, b), str(math.gcd(p, b)))
        add("gcd %d %d" % (p, p - 1), "1")

    # -- signed/bitwise identities on structured negatives --------------
    # (last: most redundant family; small-count truncation drops here)
    for k in SMALL_KS[:8]:
        for base in ((1 << k) - 1, 1 << k, (1 << k) + 1):
            if base < 1:
                continue
            for a in (base, -base):
                add("and %d %d" % (a, -a), str(a & -a))
                add("or %d %d" % (a, -a), str(a | -a))
                add("xor %d %d" % (a, -a), str(a ^ -a))
                add("not %d" % a, str(~a))
                add("xor %d %d" % (a, a), "0")
                add("and %d 0" % a, "0")
                add("or %d 0" % a, str(a))
                add("shr %d %d" % (a, k), str(a >> k))
                add("shl %d %d" % (a, k), str(a << k))

    return out


def random_cases(rng, count):
    """Seeded structured block — distribution deliberately distinct from
    corpus.py (no limb windows / Fibonacci / near-quotients; includes
    error cases). Sizes cluster at word multiples and small bit counts;
    ops cover add/sub/gcd/shl/shr/and/or/xor/not/neg/cmp/divrem."""
    out = []
    for _ in range(count):
        kind = rng.randrange(10)
        if kind <= 3:
            # word-multiple or small sizes, structured magnitudes
            na = rng.choice((1, 1, 2, 2, 3, 4, 8, 16, 32, 64, 128))
            bits = na * 64 if rng.random() < 0.5 else \
                rng.randint(1, min(na * 64, 200))
            ma = magnitude(rng, bits)
            mb = magnitude(rng, rng.choice((1, 1, 2, 4, 8, 16, 64,
                                            max(1, bits // 2), bits)))
        elif kind == 4:
            # 2^k boundaries with structured partners
            k = rng.choice(BOUND_KS)
            ma = rng.choice((1 << k, (1 << k) - 1, (1 << k) + 1,
                             (1 << k) // 2 + 1))
            mb = rng.choice((1 << k, (1 << k) - 1, 1, 0, -1,
                             rng.getrandbits(k + 1)))
        elif kind == 5:
            # cancellation family
            k = rng.choice(SMALL_KS + [1000, 2000])
            ma = (1 << k) + rng.randint(-2, 2)
            mb = ma + rng.choice((-2, -1, 0, 1, 2))
        else:
            ma = rng.getrandbits(rng.randint(1, 4096)) or 1
            mb = rng.getrandbits(rng.randint(1, 4096)) or 1
        sa = rng.choice((1, 1, -1))
        sb = rng.choice((1, 1, -1))
        if ma == 0:
            sa = 1
        if mb == 0:
            sb = 1
        a, b = sa * ma, sb * mb

        op = rng.randrange(14)
        if op == 0 or op == 1:
            out.append(("add %d %d" % (a, b), str(a + b)))
        elif op == 2 or op == 3:
            out.append(("sub %d %d" % (a, b), str(a - b)))
        elif op == 4:
            out.append(("gcd %d %d" % (a, b), str(math.gcd(a, b))))
        elif op == 5 or op == 6:
            k = shift_amount(rng)
            if isinstance(k, str):        # error probe
                out.append(("%s %d %s" % ("shl" if op == 5 else "shr",
                                          a, k), error_for_shift(k)))
            elif op == 5:
                out.append(("shl %d %d" % (a, k), str(a << k)))
            else:
                out.append(("shr %d %d" % (a, k), str(a >> k)))
        elif op == 7:
            name = rng.choice(("and", "or", "xor"))
            f = {"and": lambda x, y: x & y,
                 "or": lambda x, y: x | y,
                 "xor": lambda x, y: x ^ y}[name]
            out.append(("%s %d %d" % (name, a, b), str(f(a, b))))
        elif op == 8:
            if rng.randrange(2):
                out.append(("not %d" % a, str(~a)))
            else:
                out.append(("neg %d" % a, str(-a)))
        elif op == 9:
            out.append(("cmp %d %d" % (a, b),
                        "-1" if a < b else ("1" if a > b else "0")))
        else:
            if b == 0:
                b = rng.choice((-1, 1, 1 << 32, -(1 << 32)))
            q, r = _divrem(a, b)
            out.append(("divrem %d %d" % (a, b), "%d %d" % (q, r)))
    return out


def magnitude(rng, bits):
    if bits <= 0:
        return 0
    c = rng.random()
    if c < 0.25:
        return rng.getrandbits(bits) | (1 << (bits - 1))
    if c < 0.40:
        return (1 << bits) - 1
    if c < 0.50:
        return (1 << (bits - 1)) - 1 if bits > 1 else 0
    if c < 0.60:
        return ((1 << bits) - 1) // 3
    if c < 0.70:
        return 1 << rng.randrange(bits)
    return rng.getrandbits(bits)


def shift_amount(rng):
    """Shift amount, occasionally an error probe token."""
    c = rng.random()
    if c < 0.06:
        return rng.choice(["-1", "-100", "abc", "", "10001", "99999"])
    if c < 0.12:
        return rng.choice((0, 1, 63, 64, 65, 127, 128, 129,
                           9999, 10000))
    return rng.randrange(0, 300)


def error_for_shift(tok):
    """Expected replay output for a shift request with error token
    `tok` (shift_amount only emits error tokens as strings)."""
    if tok in ("", "abc"):
        return "invalid"       # unparseable (or arity collapse for "")
    if tok.startswith("-"):
        return "domain"        # negative shift
    return "domain" if int(tok) > 10000 else "invalid"  # unreachable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=165)
    parser.add_argument("--count", type=int, default=10000, help="total requests per driver")
    parser.add_argument("drivers", nargs="+", type=Path)
    args = parser.parse_args()
    fixed = edge_cases()
    if args.count < len(fixed):
        parser.error(f"count must include all {len(fixed)} fixed cases")
    drivers = [p.resolve(strict=True) for p in args.drivers]
    rng = random.Random(args.seed)
    done = 0
    while done < args.count:
        rows = fixed if not done else random_cases(rng, min(4096, args.count - done))
        for driver in drivers:
            try:
                verify(driver, rows, args.seed, 180)
            except (ValueError, RuntimeError) as exc:
                raise RuntimeError(f"{driver}: seed={args.seed}, offset={done}") from exc
        done += len(rows)
    print(f"seed={args.seed}, fixed={len(fixed)}, answers={done} per driver, drivers={len(drivers)}")


if __name__ == "__main__":
    main()
