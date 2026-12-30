#!/usr/bin/env python3
"""check_auto.py - RZ-Q141 differential test for the desktop native W64
replay: "mul a b" decimal lines vs Python exact integers.

Standalone, stdlib only, Python 3.10 compatible. Usage:

    check_auto.py [--seed N] [--random N] [--boundary N] [--timeout S]
                  driver [driver ...]

Each driver is one replay executable path. Vectors are generated
in-process (default 1200 random plus up to 400 boundary vectors) and
fed through stdin as one batch per driver - never through argv, so
the argv size limit cannot bite. Every vector is a signed pair; the
expected result is the exact Python product.

Detection: a wrong result, a missing output line and an extra output
line are each reported with the driver, line number and vector tag.
The check stops at the first mismatch per driver, then continues with
the remaining drivers; the exit status is 1 if any driver failed.
"""
import argparse
import random
import subprocess
import sys

if hasattr(sys, "set_int_max_str_digits"):
    # 3.11+ caps int-to-decimal conversion; 16384-bit products need
    # about 9900 digits.
    sys.set_int_max_str_digits(100000)

WORD_BITS = 64
MAX_WORDS = 256          # 16384 bits
MAX_BITS = WORD_BITS * MAX_WORDS

# Bit positions around W64 word boundaries, up to 16384 bits.
EDGE_BITS = [1, 7, 8, 15, 16, 31, 32, 63, 64, 65, 95, 96, 127, 128,
             191, 192, 255, 256, 383, 384, 511, 512, 1023, 1024,
             2047, 2048, 4095, 4096, 8191, 8192, 16383, 16384]

LEAVES = (24, 32, 48, 64, 96, 128, 192, 256)  # W64 words


def _signed(rng, v):
    """Apply a random sign; keep 0 positive."""
    if v and rng.randrange(2):
        return -v
    return v


def boundary_vectors(rng, budget):
    """Boundary-class vectors; returns at most `budget` tagged pairs."""
    vecs = []

    def add(tag, a, b):
        if len(vecs) < budget:
            vecs.append((tag, _signed(rng, a), _signed(rng, b)))

    # 1. Zero-carry boundary values (72): single bits, (2^k-1),
    #    (2^k+1), zeros and small negatives - the carry-chain stress
    #    set around every word boundary.
    vals = [0, 1, -1, 2, -2]
    for k in EDGE_BITS:
        vals += [1 << k, -(1 << k), (1 << k) - 1, -((1 << k) - 1),
                 (1 << k) + 1, -((1 << k) + 1)]
    xs, ys = vals[::3], vals[::5]
    made = 0
    i = j = 0
    while made < 72 and len(vecs) < budget:
        add("zero-carry", xs[i % len(xs)], ys[j % len(ys)])
        i += 1
        j += 3
        made += 1

    # 2. All ones at word-multiple sizes, against ones and randoms (44).
    for k in (64, 128, 192, 256, 384, 512, 1024, 2048, 4096, 8192,
              16384):
        m = (1 << k) - 1
        add("all-ones", m, m)
        add("all-ones", -m, m)
        add("all-ones", m, rng.getrandbits(k))
        add("all-ones", rng.getrandbits(k), -m)

    # 3. Opposite halves (90): a = aH*2^h + aL and b = bH*2^h + bL
    #    with half differences built to be -1/0/+1, so
    #    all nine sign combinations of (aH - aL) and (bL - bH) occur.
    for h in (64, 128, 192, 256, 384, 512, 1024, 2048, 4096, 8192):
        mask = (1 << h) - 1
        for da in (-1, 0, 1):
            aL = rng.getrandbits(h)
            if da == -1:
                aL = max(aL, 1)
                aH = aL - 1
            elif da == 1:
                aH = (aL + 1) & mask  # may wrap: also a huge difference
            else:
                aH = aL
            a = (aH << h) | aL
            for db in (-1, 0, 1):
                bL = rng.getrandbits(h)
                if db == -1:
                    bL = max(bL, 1)
                    bH = bL - 1
                elif db == 1:
                    bH = (bL + 1) & mask
                else:
                    bH = bL
                b = (bH << h) | bL
                add("opposite-halves", a, b)

    # 4. Sparse operands (32): a handful of bits set up to 16384 bits.
    for _ in range(32):
        na = rng.choice((64, 256, 1024, 4096, 16384))
        nb = rng.choice((64, 256, 1024, 4096, 16384))
        a = 0
        for p in rng.sample(range(na), min(rng.randint(1, 8), na)):
            a |= 1 << p
        b = 0
        for p in rng.sample(range(nb), min(rng.randint(1, 8), nb)):
            b |= 1 << p
        add("sparse", a, b)

    # 5. Unequal lengths (32).
    for _ in range(32):
        na = rng.randint(1, MAX_WORDS)
        nb = rng.randint(1, MAX_WORDS)
        if na == nb:
            nb = nb % MAX_WORDS + 1
        a = rng.getrandbits(na * WORD_BITS)
        b = rng.getrandbits(nb * WORD_BITS)
        add("unequal", a, b)

    # 6. Lengths right at the W64 leaf thresholds, odd and even,
    #    including mismatched-pair lengths around the threshold (120).
    for leaf in LEAVES:
        for off in (-2, -1, 0, 1, 2):
            n = leaf + off
            if not 1 <= n <= MAX_WORDS:
                continue
            a = rng.getrandbits(n * WORD_BITS)
            b = rng.getrandbits(n * WORD_BITS)
            add("leaf-near", a, b)
            add("leaf-near", -a, _signed(rng, b))
            nb = n + rng.choice((-1, 1))
            if 1 <= nb <= MAX_WORDS:
                add("leaf-near", a, rng.getrandbits(nb * WORD_BITS))

    return vecs


def random_vectors(rng, count):
    out = []
    for _ in range(count):
        na = rng.randint(1, MAX_WORDS)
        nb = rng.randint(1, MAX_WORDS)
        # Bias half of the random vectors toward small operands.
        if rng.randrange(2):
            na = min(na, 8)
            nb = min(nb, 8)
        a = rng.getrandbits(na * WORD_BITS)
        b = rng.getrandbits(nb * WORD_BITS)
        out.append(("random", _signed(rng, a), _signed(rng, b)))
    return out


def build_vectors(seed, n_random, n_boundary):
    rng = random.Random(seed)
    vecs = boundary_vectors(rng, n_boundary)
    vecs += random_vectors(rng, n_random)
    # Exact canonical lengths at dispatch gates, including the 1/16 imbalance.
    for n in (47,48,49,63,64,65,95,96,97,128,255,256,257,511,512,513):
        for m in {n, n-1, n-n//16, n-n//16-1}:
            a = (1 << (64*n))-1
            b = (1 << (64*m-1)) | rng.getrandbits(64*m-1)
            vecs.extend([("dispatch",a,-b),("dispatch",-b,a)])
    return vecs


def check_driver(driver, vecs, timeout):
    """Run one batch through a driver; return an error string or None."""
    payload = "".join("mul %d %d\n" % (a, b) for _, a, b in vecs)
    expected = [str(a * b) for _, a, b in vecs]
    try:
        proc = subprocess.run([str(driver)], input=payload.encode(),
                              stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "%s: timeout after %ds" % (driver, timeout)
    out = proc.stdout.replace(b"\r\n", b"\n").decode("utf-8", "replace")
    got = out.splitlines()
    if proc.returncode != 0:
        return ("%s: exit status %d, stderr: %s"
                % (driver, proc.returncode,
                   proc.stderr.decode("utf-8", "replace")[:200]))
    if len(got) < len(expected):
        i = len(got)
        tag, a, b = vecs[i]
        return ("%s: MISSING output after %d lines: vector #%d (%s) "
                "'mul %d %d' produced nothing"
                % (driver, i, i + 1, tag, a, b))
    if len(got) > len(expected):
        return ("%s: EXTRA output: %d lines for %d vectors, first extra "
                "line %r" % (driver, len(got), len(expected),
                             got[len(expected)][:80]))
    for i, (exp, line) in enumerate(zip(expected, got)):
        if exp != line:
            tag, a, b = vecs[i]
            return ("%s: WRONG result at vector #%d (%s): 'mul %d %d'\n"
                    "  expected: %s\n  got:      %s"
                    % (driver, i + 1, tag, a, b, exp[:160], line[:160]))
    return None


def main():
    parser = argparse.ArgumentParser(
        description="Differential mul check for W64 native replay drivers")
    parser.add_argument("drivers", nargs="+",
                        help="replay executable path(s)")
    parser.add_argument("--seed", type=int, default=141)
    parser.add_argument("--random", type=int, default=1200,
                        help="number of random vectors (default 1200)")
    parser.add_argument("--boundary", type=int, default=400,
                        help="boundary-vector budget, capped at 400 "
                             "(default 400)")
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    if args.random < 0 or args.boundary < 0:
        parser.error("counts must be non-negative")
    n_boundary = min(args.boundary, 400)
    vecs = build_vectors(args.seed, args.random, n_boundary)
    failed = 0
    for driver in args.drivers:
        err = check_driver(driver, vecs, args.timeout)
        if err:
            failed += 1
            print("FAIL", err)
        else:
            print("OK %s: %d vectors (random=%d boundary-budget=%d plus dispatch), seed=%d"
                  % (driver, len(vecs), args.random, n_boundary,
                     args.seed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())