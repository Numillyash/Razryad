#!/usr/bin/env python3
"""RZ-Q174: rootrem differential test for Razryad replay drivers.

Usage: python3 check_root_large.py DRIVER [DRIVER2 ...]

Sends batched "rootrem a k" requests to each replay driver and compares
every answer against an independent Python oracle (integer Newton from
above plus exact power repair; no library code involved). Covers signed
odd negatives, positives, exact powers and neighbors, degrees
3,4,5,7,16,31,32,33,127 around 1024/2048/4096/8192 bits plus random
sizes, and the error contracts (k=0, negative-even, k>10000, garbage).

Exit code 0 only when every driver matches on every case.
"""
import random
import subprocess
import sys

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(100000)

DEGREES = [3, 4, 5, 7, 16, 31, 32, 33, 127]
SIZES = [1024, 2048, 4096, 8192]
K_MAX = 10000  # replay driver gate (exponent_arg bound)


def iroot(n, k):
    """Floor k-th root of n >= 0: Newton from above, then exact repair."""
    if n == 0:
        return 0
    bits = n.bit_length()
    x = 1 << ((bits + k - 1) // k)  # strict upper bound for n > 0
    while True:
        y = ((k - 1) * x + n // x ** (k - 1)) // k
        if y >= x:
            break
        x = y
    while x ** k > n:
        x -= 1
    while (x + 1) ** k <= n:
        x += 1
    return x


def expected(a, k):
    """Expected replay answer for rootrem(a, k), or an error token."""
    if k == 0 or (a < 0 and k % 2 == 0) or k > K_MAX:
        return "domain"
    if a == 0:
        return "0 0"
    s = iroot(abs(a), k)
    if a < 0:
        s = -s
    return f"{s} {a - s ** k}"


def build_cases():
    random.seed(174)
    cases = []  # (request line, expected answer)

    def add(a, k):
        cases.append((f"rootrem {a} {k}", expected(a, k)))

    # Exact powers and neighbors around the size set; signed odd
    # negatives for odd degrees.
    for k in DEGREES:
        for bits in SIZES:
            sb = max(2, bits // k)
            for _ in range(10):
                s = random.getrandbits(sb) | (1 << (sb - 1))
                n = s ** k
                add(n, k)
                add(n + 1, k)
                add(n - 1, k)
                if k % 2 == 1:
                    add(-n, k)
                    add(-n + 1, k)
                    add(-n - 1, k)
            # Random magnitudes and signs at this degree.
            for _ in range(12):
                b = random.randint(max(1, bits // 8), bits)
                a = random.getrandbits(b) | (1 << (b - 1))
                if random.random() < 0.5:
                    a = -a
                add(a, k)

    # Boundary magnitudes across degrees: zero, units, word boundaries.
    for k in DEGREES:
        for a in (0, 1, -1, 2, -2, 3, -3):
            add(a, k)
        for b in (63, 64, 65, 127, 128, 129, 255, 256, 1023, 1024, 1025,
                  2047, 2048, 2049, 4095, 4096, 4097, 8191, 8192, 8193):
            p = 1 << b
            add(p, k)
            add(p - 1, k)
            add(p + 1, k)
            if k % 2 == 1:
                add(-p, k)
                add(-p + 1, k)
                add(-p - 1, k)
        # Degree >= magnitude: unit-root path.
        for a in (5, -5, 12345678901234567890, -12345678901234567890):
            add(a, max(k, 64))

    # Degree 1 and the unit degree, zero dividend.
    for k in (1, 2):
        for a in (0, 1, -1, 7, -7, 1024, -1024, 2 ** 2048, -(2 ** 2048)):
            add(a, k)

    # Exercise every recursive degree near the first split, including
    # a carry when the high root is an all-ones word sequence.
    for k in range(3, 33):
        for bits in (4095, 4096, 4097, 8192):
            add((1 << bits) - 1, k)
            add((1 << (bits - 1)) | random.getrandbits(bits - 1), k)
        for t in (1, 2):
            n = 1 << (64 * k * ((64 + k - 1) // k + t))
            for delta in (-1, 0, 1):
                add(n + delta, k)

    # Error contracts.
    for line, tok in (
        ("rootrem 8 0", "domain"),
        ("rootrem -8 4", "domain"),
        ("rootrem -8 127", None),  # valid: odd degree on negative
        (f"rootrem 8 {K_MAX + 1}", "domain"),
        (f"rootrem 8 -1", "domain"),
        ("rootrem abc 3", "invalid"),
        ("rootrem 8 xyz", "invalid"),
    ):
        if tok is None:
            cases.append((line, expected(-8, 127)))
        else:
            cases.append((line, tok))

    assert 3000 <= len(cases) <= 6000, len(cases)
    return cases


def run_driver(path, cases):
    """Batch-send all requests, drain answers concurrently, compare."""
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
                print(f"{path}: MISMATCH {line[:70]} got={got[:70]} want={want[:70]}")
    print(f"{path}: {len(cases)} cases, {bad} mismatches")
    return bad


def main():
    if len(sys.argv) < 2:
        print(__doc__.strip())
        return 2
    cases = build_cases()
    print(f"cases: {len(cases)} (degrees {DEGREES}, sizes {SIZES})")
    total = 0
    for path in sys.argv[1:]:
        bad = run_driver(path, cases)
        if bad is None:
            return 1
        total += bad
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())