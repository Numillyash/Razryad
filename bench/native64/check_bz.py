#!/usr/bin/env python3
"""RZ-Q176: Burnikel-Ziegler 2n/n divrem differential test.

Usage: python3 check_bz.py DRIVER [DRIVER2 ...]

Sends batched "divrem a b" requests to each replay driver and compares
against the Euclidean Python oracle: q, r = divmod(a, abs(b)) with the
quotient sign reversed for b < 0 (unique Euclidean split, r >= 0).

Focus: 2n-word dividends over n-word normalized divisors for n in
31, 32, 33, 63, 64, 65, 128, 129, 130, 192, 256, 258 W64 words — the Burnikel-Ziegler
split shape. Per size: random normalized dividends/divisors (all
signs), near-saturation divisors 2^(64n) - delta with heavy top
halves, overestimation-prone divisors 2^(64n-1) + 1 with dividends
forcing top quotient digits 1..3, exact multiples q*b and +-1
neighbors, and zero dividends. Error contracts (zero divisor ->
division_by_zero, garbage -> invalid) included. Deterministic
(seed 176); 852 cases total. Decimal digit limit raised to 100000
(up to 65536-bit dividends).

Exit code 0 only when every driver matches on every case.
"""
import random
import subprocess
import sys

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(100000)

SIZES = [31, 32, 33, 63, 64, 65, 128, 129, 130, 192, 256, 258]  # divisor words (W64)


def oracle(a, b):
    """Expected replay answer for divrem(a, b)."""
    if b == 0:
        return "division_by_zero"
    q, r = divmod(a, abs(b))
    if b < 0:
        q = -q
    return f"{q} {r}"


def build():
    random.seed(176)
    cases = []

    def add(a, b):
        cases.append((f"divrem {a} {b}", oracle(a, b)))

    def signed(x):
        return -x if random.random() < 0.5 else x

    def norm_b(nb):
        # Normalized n-word divisor: MSB set, random low bits.
        return (1 << (nb - 1)) | random.getrandbits(nb - 1)

    # Error contracts (fixed, early).
    add(0, 0)
    add(7, 0)
    add(-7, 0)
    cases.append(("divrem abc 5", "invalid"))
    cases.append(("divrem 5 xyz", "invalid"))
    cases.append(("divrem 5", "invalid"))

    for n in SIZES:
        nb = 64 * n            # divisor bits
        na = 2 * nb            # dividend bits (2n words)
        full_a = (1 << na) - 1

        # Random normalized 2n/n pairs, all signs.
        for _ in range(16):
            b = signed(norm_b(nb))
            a = signed(random.getrandbits(na))
            add(a, b)

        # Near saturation: divisor 2^(64n) - delta, dividend filling
        # the top half (high words >= divisor stress the split).
        for delta in (1, 2, 3, 1 << 32, (1 << 40) + 7, (1 << nb) // 3):
            b = signed((1 << nb) - delta)
            a = signed(full_a - random.getrandbits(nb))
            add(a, b)
            add(a - 1, b)

        # Overestimation: divisor just above a power of two makes the
        # high-word estimate overshoot; dividends force top digits 1..3.
        b = signed((1 << (nb - 1)) + 1)
        for j in (1, 2, 3):
            base = j * ((1 << (nb - 1)) + 1) * (1 << nb)
            add(signed(base + random.getrandbits(nb - 1)), b)
            add(signed(base - 1), b)

        # Exact multiples and +-1 neighbors across sign combinations.
        for _ in range(10):
            b = signed(norm_b(nb))
            q = random.getrandbits(nb) | (1 << (nb - 1))  # nb bits: a stays within 2n words
            a = q * abs(b)
            for d in (-1, 0, 1):
                add(signed(a + d), b)

        # Zero dividend over a large normalized divisor.
        add(0, signed(norm_b(nb)))

    # Force saturation and two corrections in the first 3h/2h step.
    for n in (34, 64, 66, 128, 256, 512):
        B = 1 << (32*n)
        b = (B//2)*B + B-1
        for u in (b-1, (B-1)*(B//2)):
            for sign in (-1, 1):
                add(sign*u*B*B, b)
                add(sign*(u*B*B + B-1), -b)

    # Prefix equal to the divisor: exercise the sparse fallback, including
    # low >= b, where the low quotient is not zero.
    for n in (130, 256, 512):
        B = 1 << (64*n)
        b = B//2 + 17
        for low in (0, 1, b-1, b, b+1, B-1):
            add(b*B + low, b)

    assert 500 <= len(cases) <= 1200, len(cases)
    return cases


def run_driver(path, cases):
    proc = subprocess.Popen(
        [path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        text=True, bufsize=1,
    )
    payload = "\n".join(line for line, _ in cases) + "\n"
    # communicate() writes stdin and reads stdout concurrently, so a
    # block-buffered driver cannot deadlock against the pipe buffer.
    out, _ = proc.communicate(payload)
    if proc.returncode != 0:
        print(f"{path}: driver exited {proc.returncode}")
        return None
    answers = out.split("\n")
    if answers and answers[-1] == "":
        answers.pop()
    if len(answers) != len(cases):
        print(f"{path}: got {len(answers)} answers for {len(cases)} cases")
        return None
    bad = 0
    for (line, want), got in zip(cases, answers):
        if got.strip() != want:
            bad += 1
            if bad <= 10:
                print(f"{path}: MISMATCH {line[:80]} got={got[:80]} "
                      f"want={want[:80]}")
    print(f"{path}: {len(cases)} cases, {bad} mismatches")
    return bad


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__.strip())
        return 2
    cases = build()
    print(f"cases: {len(cases)} (seed 176, sizes {SIZES} words)")
    total = 0
    for path in args:
        bad = run_driver(path, cases)
        if bad is None:
            return 1
        total += bad
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())