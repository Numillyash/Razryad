#!/usr/bin/env python3
"""RZ-Q175: divrem differential test for Razryad replay drivers.

Usage: python3 check_div_large.py [--count N] DRIVER [DRIVER2 ...]

Sends batched "divrem a b" requests to each replay driver and compares
every answer against the Euclidean Python oracle (r >= 0; with
divmod(a, abs(b)), reversing only the quotient for b < 0).

Coverage: all four sign combinations including zero dividend, exact
divisions and +-1 neighbors, carries across quotient words, one-word
divisors, near-equal lengths (Knuth digits == 1), very asymmetric
ratios, word-boundary divisors, random lengths up to 8192 bits, and
the error contracts (zero divisor -> division_by_zero, garbage ->
invalid). Deterministic (seed 175); default ~100000 cases.

Exit code 0 only when every driver matches on every case.
"""
import random
import subprocess
import sys

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(100000)


def euclid(a, b):
    """Expected replay answer for divrem(a, b)."""
    if b == 0:
        return "division_by_zero"
    q, r = divmod(a, abs(b))
    if b < 0:
        q = -q
    return f"{q} {r}"


def build(count):
    random.seed(175)
    cases = []

    def add(a, b):
        cases.append((f"divrem {a} {b}", euclid(a, b)))

    def signed_bits(bits):
        a = random.getrandbits(bits) | (1 << (bits - 1)) if bits > 0 else 0
        return -a if random.random() < 0.5 else a

    def one_word():
        b = random.getrandbits(64) | 1
        return -b if random.random() < 0.5 else b

    def boundary_words():
        k = random.randint(1, 64)
        p = 1 << (64 * k)
        return random.choice([p, p - 1, p + 1, p >> 1, (p >> 1) - 1])

    # Error contracts and zero dividend (fixed, early).
    for b in (0, 1, -1, 7, -7, 2 ** 64, -(2 ** 64), 2 ** 2048,
              -(2 ** 2048)):
        add(0, b)
    add(5, 0)
    add(-5, 0)
    add(0, 0)
    cases.append(("divrem abc 2", "invalid"))
    cases.append(("divrem 8 xyz", "invalid"))
    cases.append(("divrem 8", "invalid"))
    cases.append(("divrem 8 2 x", "invalid"))

    # Force carry through every quotient word; then isolate a zero
    # digit surrounded by nonzero digits with and without normalization.
    for words in (1, 2, 7, 8, 16, 32, 63):
        scale = 1 << (64 * words)
        for b in (scale - 3, scale + 3):
            for d in (b, -b):
                add(-((scale - 1) * b + 1), d)
                for q in (scale, scale + 1, scale**2 + 1):
                    for r in (0, 1, b - 1):
                        add(q * b + r, d)

    # Exact divisions and +-1 neighbors across sign combinations.
    for _ in range(max(1, count // 10)):
        bits = random.choice([64, 128, 256, 512, 1024, 2048, 4096])
        b = signed_bits(max(1, bits // 2)) or 1
        q = random.getrandbits(random.randint(1, max(1, bits // 2)))
        n = q * b
        d = random.choice([-1, 0, 1])
        add(n + d, b)
        add(-(n + d), b)
        add(n + d, -b)
        add(-(n + d), -b)

    # Carries across quotient words: long runs and word-boundary
    # dividends over small and boundary divisors.
    for _ in range(max(1, count // 10)):
        bits = random.choice([128, 256, 512, 1024, 2048, 4096, 8192])
        kind = random.randint(0, 3)
        if kind == 0:
            a = (1 << bits) - 1  # all-ones dividend
        elif kind == 1:
            a = int("1" * (bits // 2) + "0" * (bits // 2), 2)
            a = -a if random.random() < 0.5 else a
        elif kind == 2:
            a = (1 << bits) | 1
        else:
            a = signed_bits(bits)
        b = one_word()
        add(a, b)
        add(a, -b)
        bw = boundary_words()
        add(a, bw if random.random() < 0.5 else -bw)
        add(signed_bits(bits), random.choice([1, 2, 3, 2 ** 32, 2 ** 63,
                                              2 ** 64 - 1, -(2 ** 31)]))

    # Fill with the remaining families up to count.
    while len(cases) < count:
        pick = random.random()
        if pick < 0.25:
            # One-word divisor, large dividend.
            bits = random.choice([256, 512, 1024, 2048, 4096, 8192])
            add(signed_bits(bits), one_word())
        elif pick < 0.45:
            # Near-equal lengths (quotient 0 or 1, Knuth digits == 1).
            bits = random.choice([65, 127, 128, 129, 255, 256, 257, 512,
                                  1024, 2048, 4096])
            a = signed_bits(bits)
            lo = 1 << (bits - 1)
            hi = (1 << bits) - 1
            b = random.randint(lo, hi)
            if random.random() < 0.5:
                b = -b
            add(a, b)
        elif pick < 0.65:
            # Very asymmetric: tiny divisor, huge dividend.
            bits = random.choice([2048, 4096, 8192])
            add(signed_bits(bits), random.choice([1, 2, 3, 5, 7, 10 ** 9,
                                                  2 ** 31, 2 ** 62]))
        elif pick < 0.8:
            # Word-boundary divisor.
            bits = random.choice([512, 1024, 2048, 4096, 8192])
            bw = boundary_words()
            add(signed_bits(bits), bw if random.random() < 0.5 else -bw)
        else:
            # Random everything, both operands nonzero.
            ba = random.randint(1, 8192)
            bb = random.randint(1, min(8192, max(1, ba)))
            a, b = signed_bits(ba), signed_bits(bb)
            if not b:
                b = 1
            add(a, b)

    del cases[count:]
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
    count = 100000
    if args and args[0] == "--count":
        count = int(args[1])
        args = args[2:]
    if not args or count <= 0:
        print(__doc__.strip())
        return 2
    cases = build(count)
    print(f"cases: {len(cases)} (seed 175)")
    total = 0
    for path in args:
        bad = run_driver(path, cases)
        if bad is None:
            return 1
        total += bad
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())