#!/usr/bin/env python3
"""Differential checks for the rootrem replay command.
Use --driver path/to/replay --seed 155 --count 210000.
Deterministic: --seed fully controls the corpus; the same seed yields the
identical vector list for every build. Vectors are driven to the compiled
driver in batches via subprocess.run; each batch compares the driver's
"<q> <r>" / "domain" output against an integer-only Python reference and
prints per-chunk progress (redirect into progress.log).

Coverage (spec item 6):
  - exact signed rootrem across all degree transitions 0/1/2/3..32/33,
    above-bits (k >= bits), and degrees through 10000;
  - random odd negatives (truncation toward zero, signed remainder);
  - exact powers m^k and neighbors m^k +- 1 (both signs, odd degrees);
  - high-prefix / seed overflow / carry cases: word-aligned bit lengths
    (b % 64 == 0, all-ones top words), 2^b +- 1 +- 2 families, prefix
    extraction across word boundaries (skip % 64 == 0/1), Newton seeds
    at word boundaries, values straddling the k >= bits shortcut;
  - magnitudes from 1 to 8192 bits plus selected larger sizes
    (up to 32768 bits), input sizes bounded;
  - mathematical invariants on every result: n == q^k + r exactly,
    |r| < |n| (n != 0), sign(r) == sign(n) or r == 0, domain and zero
    behavior (degree 0, negative even degree, n == 0).

Reference: integer Newton from above with an exact integer verification
step (x^k <= n < (x+1)^k) - no floating point anywhere. Exits nonzero
and stops at the first mismatch (spec item 8).
"""
import argparse
import math
import random
import subprocess
import sys
import time

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(40000)

CHUNK = 5000
MAX_BITS = 32768          # bound on generated magnitudes
LARGER = (8193, 8320, 8448, 12288, 16384, 20000, 24576, 32768)
DEG_SPECIAL = (63, 64, 65, 100, 256, 1000, 4096, 9999, 10000)


def iroot(n, k):
    """floor k-th root of n >= 0; integer-only Newton plus exact check."""
    if n == 0:
        return 0
    if k >= n.bit_length():
        return 1  # 1 <= n < 2^k
    x = 1 << ((n.bit_length() + k - 1) // k)
    while True:
        y = ((k - 1) * x + n // x ** (k - 1)) // k
        if y >= x:
            break
        x = y
    assert x ** k <= n < (x + 1) ** k  # independent exact verification
    return x


def reference(n, k):
    """Expected driver output for BigInt::rootrem(k): '<q> <r>' or 'domain'."""
    if k > 10000 or k == 0 or (n < 0 and k % 2 == 0):
        return "domain"
    if k == 1 or n == 0:
        return f"{n} 0"
    if k == 2:
        s = math.isqrt(abs(n))
        return f"{s} {n - s * s}"
    a = abs(n)
    r = iroot(a, k)
    q = r if n >= 0 else -r
    return f"{q} {n - q ** k}"


def rand_bits(rng):
    """Bit-width sampler: dense small, medium, large, selected larger."""
    u = rng.random()
    if u < 0.55:
        return rng.randint(1, 64)
    if u < 0.82:
        return rng.randint(65, 1024)
    if u < 0.965:
        return rng.randint(1025, 8192)
    if u < 0.997:
        return rng.randint(8193, 16384)
    return rng.choice((16384, 20000, 24576, 32768))


def rel_degrees(rng, bits):
    pool = list(range(0, 34)) + list(DEG_SPECIAL)
    pool += [bits - 1, bits, bits + 1, bits // 2, 2 * bits, max(3, bits // 3)]
    return [max(0, d) for d in pool]


def gen(rng, count):
    """Deterministic corpus covering every spec class."""
    out = []

    def add(n, k):
        if 0 <= abs(n).bit_length() <= MAX_BITS or n == 0:
            out.append((n, k))

    def rand_n(rng, bits, sign=None):
        if sign is None:
            sign = rng.getrandbits(1)
        if bits == 1:
            return -1 if sign else 1
        top = rng.getrandbits(bits - 1) | (1 << (bits - 1))
        return -top if sign else top

    # 1) degree transitions: 0/1/2, 3..33, 33+, above-bits, through 10000
    n1 = int(count * 0.25)
    for _ in range(n1):
        bits = rand_bits(rng)
        n = rand_n(rng, bits)
        k = rng.choice(rel_degrees(rng, bits))
        add(n, k)

    # 2) random odd negatives (plus some negative even -> domain domain)
    n2 = int(count * 0.15)
    for _ in range(n2):
        bits = rand_bits(rng)
        n = -rand_n(rng, bits, sign=False)
        if rng.random() < 0.85:
            k = rng.randrange(1, 34) * 2 + 1  # odd 3..67 (and 1)
        else:
            k = rng.randrange(2, 34) * 2      # even -> domain
        add(n, k)

    # 3) exact powers and neighbors
    n3 = int(count * 0.20)
    for _ in range(n3):
        k = rng.choice(list(range(3, 34)) + list(DEG_SPECIAL))
        bits = rand_bits(rng)
        if k > bits:
            k = max(3, bits)
        mmax = 1 << max(1, (min(bits, 8192) + k - 1) // k)
        m = rng.randrange(2, min(mmax, 1 << 40) + 1)
        p = m ** k
        if p.bit_length() > MAX_BITS:
            continue
        base = rng.choice((p - 1, p, p + 1))
        if base == 0:
            continue
        sign = rng.getrandbits(1)
        if sign and k % 2 == 0 and rng.random() < 0.5:
            sign = 0
        add(-base if sign else base, k)

    # 4) high-prefix / seed / carry cases
    n4 = int(count * 0.18)
    word_aligned = (64, 128, 192, 256, 320, 384, 448, 512, 640, 1920, 1984,
                    4096, 8192)
    for _ in range(n4):
        kind = rng.randrange(6)
        if kind == 0:
            # 2^b +- 1 +- 2 across word-aligned and random widths
            b = rng.choice(list(word_aligned) + [rand_bits(rng)
                                                 for _ in range(3)])
            b = min(b, MAX_BITS)
            p = 1 << b
            n = rng.choice((p - 2, p - 1, p, p + 1, p + 2))
            k = rng.choice([3, 5, 7, 31, 32, 33, 64, 100, b - 1, b, b + 1,
                            max(3, b // 2), 1000])
        elif kind == 1:
            # all-ones top word: bits lands exactly on a word multiple
            b = rng.choice([w for w in word_aligned if 65 <= w <= 8192])
            n = (1 << b) - 1
            k = rng.choice([3, 4, 7, 31, 32, 33, 64, b - 1, b, b + 1,
                            max(3, b // 2)])
        elif kind == 2:
            # random low bits under an all-ones (or near-all-ones) prefix
            b = min(rand_bits(rng), MAX_BITS)
            if b <= 64:
                n = (1 << b) - 1
            else:
                top = (1 << 64) - 1 - rng.randrange(0, 1 << rng.randint(0, 20))
                n = (top << (b - 64)) | rng.getrandbits(b - 64)
                n |= 1 << (b - 1)
            k = rng.choice([3, 5, 7, 31, 32, 33, 64, 1000, b - 1, b, b + 1])
        elif kind == 3:
            # prefix extraction across a word boundary: skip % 64 in {0, 1}
            k = rng.choice((3, 7, 31))
            b = min(k * 64 + rng.choice((0, 1, 63, 64, 65, 127, 128)), MAX_BITS)
            n = rand_n(rng, b)
        elif kind == 4:
            # cube / 31st-root neighbors of huge powers (seed near 2^e)
            k = rng.choice((3, 31))
            b = rng.choice((192, 448, 1984, 4096, 8192, 16384))
            m = 1 << ((b - 1) // k)
            p = m ** k
            n = rng.choice((p, p + 1, (1 << b) - 1, (1 << b) - 2))
            n = min(n, (1 << MAX_BITS) - 1)
        else:
            # values straddling the k >= bits shortcut boundary
            b = min(rand_bits(rng), 256)
            n = rand_n(rng, b)
            k = rng.choice((b - 1, b, b + 1, b + 2, max(0, b - 2)))
        if n != 0 and n.bit_length() <= MAX_BITS:
            add(n, max(0, k))
            if rng.random() < 0.4:
                add(-n, max(0, k))  # odd/even covered by reference rules

    # 5) exhaustive small sweep over the transition degrees
    n5 = int(count * 0.10)
    small_degs = sorted({*range(0, 34), *DEG_SPECIAL, 63, 64, 65})
    for _ in range(n5):
        n = rng.randint(-256, 256)
        add(n, rng.choice(small_degs))

    # 6) zero and domain specials
    n6 = int(count * 0.02)
    for _ in range(n6):
        k = rng.choice([0, 1, 2, 3, 31, 32, 33, 64, 1000, 10000])
        add(0, k)
        add(rng.choice((-1, 1, -2, 2, -(1 << 63), 1 << 63, -(1 << 64),
                        1 << 64)), rng.choice([0, 2, 3, 4, 33, 64, 10000]))

    # 7) fully random remainder
    n7 = count - len(out)
    for _ in range(max(0, n7)):
        bits = rand_bits(rng)
        n = rand_n(rng, bits)
        u = rng.random()
        if u < 0.6:
            k = rng.randint(3, 33)
        elif u < 0.9:
            k = rng.randint(0, 10000)
        else:
            k = rng.choice(list(DEG_SPECIAL))
        add(n, k)
    return out[:count]


def check_line(vec, got, want):
    """Exact comparison plus mathematical invariants on the result."""
    n, k = vec
    if got != want:
        return (f"MISMATCH n={n!r} k={k}: got {got!r} want {want!r}")
    if got != "domain" and n != 0:
        qs, rs = got.split(" ")
        q, r = int(qs), int(rs)
        if k >= 2:
            if q ** k + r != n:
                return f"INVARIANT n={n!r} k={k}: q^k+r != n ({got})"
            if not (abs(r) < abs(n)):
                return f"INVARIANT n={n!r} k={k}: |r| >= |n| ({got})"
            if r != 0 and (r > 0) != (n > 0):
                return f"INVARIANT n={n!r} k={k}: remainder sign ({got})"
        if k >= 3:
            a = abs(n)
            qq = abs(q)
            if not (qq ** k <= a < (qq + 1) ** k):
                return f"INVARIANT n={n!r} k={k}: truncation ({got})"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=155)
    ap.add_argument("--count", type=int, default=210000)
    ap.add_argument("--driver", required=True)
    ap.add_argument("--tag", default="build")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    t0 = time.time()
    vectors = gen(rng, args.count)
    gen_s = time.time() - t0
    print(f"[{args.tag}] seed={args.seed} count={args.count} "
          f"generated={len(vectors)} in {gen_s:.1f}s", flush=True)

    done = 0
    chunks = (len(vectors) + CHUNK - 1) // CHUNK
    for ci in range(chunks):
        batch = vectors[ci * CHUNK:(ci + 1) * CHUNK]
        stdin = "".join(f"rootrem {n} {k}\n" for n, k in batch)
        t1 = time.time()
        proc = subprocess.run([args.driver], input=stdin,
                              capture_output=True, text=True, timeout=1800)
        if proc.returncode != 0:
            print(f"[{args.tag}] DRIVER FAILED rc={proc.returncode}",
                  flush=True)
            print(proc.stdout[-2000:], proc.stderr[-2000:], flush=True)
            sys.exit(1)
        lines = proc.stdout.splitlines()
        if len(lines) != len(batch):
            print(f"[{args.tag}] OUTPUT LENGTH {len(lines)} != "
                  f"{len(batch)} at chunk {ci}", flush=True)
            sys.exit(1)
        for vec, got in zip(batch, lines):
            err = check_line(vec, got, reference(*vec))
            if err:
                print(f"[{args.tag}] STOP chunk {ci}: {err}", flush=True)
                sys.exit(1)
        done += len(batch)
        print(f"[{args.tag}] chunk {ci + 1}/{chunks} cases={done} "
              f"batch={time.time() - t1:.2f}s "
              f"total={time.time() - t0:.1f}s", flush=True)

    print(f"[{args.tag}] PASS: {done} cases, 0 mismatches, "
          f"{time.time() - t0:.1f}s total", flush=True)


if __name__ == "__main__":
    main()
