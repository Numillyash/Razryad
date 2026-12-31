#!/usr/bin/env python3
"""RZ-Q151: deep differential + lifetime stress for the Razryad fast W64
C ABI provider, driven through the staged Python wrapper (bindings/python).

Requirements:
  RAZRYAD_LIBRARY  path to the provider shared library (read by the wrapper)
  PYTHONPATH       must include the bindings/python directory
  Python 3.10+

Usage:
  python3 abi_stress.py --seed 151 --count 500000 [--tag hw] [--log FILE]

Deterministic cases from --seed. Every result is checked against an
independent pure-Python oracle (integers, math.gcd/lcm/comb/factorial,
isqrt, Newton-free binary-search integer roots; division oracles derive
from Python's Euclidean/floor rules, never from the native code). Case
and per-op-category counts are appended to the log after each bounded
50000-case chunk. Exits nonzero on the first mismatch. Only real
provider handles are ever passed to the ABI (no invalid native
pointers); failure-semantics probes use valid handles with contract
violations that the provider rejects before any dereference.
"""
import argparse
import copy
import gc
import math
import os
import pickle
import random
import sys
import time
import weakref
from datetime import datetime, timezone

if sys.version_info < (3, 10):
    sys.exit("abi_stress.py requires Python 3.10+")
try:
    sys.set_int_max_str_digits(40000)
except AttributeError:
    pass

if not os.environ.get("RAZRYAD_LIBRARY"):
    sys.exit("RAZRYAD_LIBRARY must point at the provider shared library")
try:
    import ctypes as c
    import razryad as r
    from razryad import BigInt as N
except ImportError as err:
    sys.exit("cannot import the razryad wrapper (set PYTHONPATH): %s" % err)

CHUNK = 50000
SMALL_MAX = 10000
BIG_BITS = (1, 8, 32, 64, 128, 256, 512, 1024, 2048)

op_counts = {}
cases_done = 0
log_path = None
log_fh = None
_t_start = time.time()


def log(line):
    if log_fh is not None:
        log_fh.write(line + "\n")
        log_fh.flush()
        os.fsync(log_fh.fileno())


def bump(cat, n=1):
    op_counts[cat] = op_counts.get(cat, 0) + n


def fail(what, ctx, got, exp):
    log("FAIL %s | %s | seed-case %s | got=%r expected=%r | done=%d cases"
        % (what, ctx, ctx, got, exp, cases_done))
    print("MISMATCH: %s | %s | got=%r expected=%r" % (what, ctx, got, exp),
          file=sys.stderr)
    sys.exit(1)


def check(got, exp, what, ctx):
    bump(what.split()[0])
    if got != exp:
        fail(what, ctx, got, exp)


def check_bool(got, exp, what, ctx):
    bump(what.split()[0])
    if bool(got) is not bool(exp):
        fail(what, ctx, got, exp)


def ival(x):
    return int(x)


# ---------------------------------------------------------------- oracles
def fib_py(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def iroot(m, n):
    """Largest x with x**n <= m (m >= 0). Independent binary search."""
    if m == 0:
        return 0
    lo = 0
    hi = 1 << ((m.bit_length() + n - 1) // n)  # hi**n > m
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if mid ** n <= m:
            lo = mid
        else:
            hi = mid
    return lo


def rootrem_oracle(a, n):
    if n == 1:
        return (a, 0)
    if a == 0:
        return (0, 0)
    if a < 0 and n % 2 == 0:
        return None  # domain
    if n == 2:
        s = math.isqrt(a)
        return (s, a - s * s)
    rt = iroot(abs(a), n)
    root = -rt if a < 0 else rt
    return (root, a - root ** n)


def divrem_oracle(a, b):
    """Euclidean: 0 <= r < |b|, a == q*b + r."""
    rem = a % abs(b)
    return ((a - rem) // b, rem)


def rand_signed(rng, bits=None):
    v = rng.getrandbits(bits or rng.choice(BIG_BITS))
    return -v if rng.random() < 0.5 else v


def div_operands(rng, shape):
    if shape == "pow2":
        b = 1 << rng.randint(0, 300)
    elif shape == "short":
        b = rng.getrandbits(rng.randint(1, 7 * 64)) or 1
    elif shape == "samebit":
        bl = rng.randint(1, 1024)
        top = 1 << (bl - 1)
        b = top | rng.getrandbits(bl - 1) if bl > 1 else 1
        a = top | rng.getrandbits(bl - 1) if bl > 1 else 1
        a = max(a, b)
    elif shape == "stopbit":
        bl = rng.randint(64, 2048)
        b = (1 << (bl - 1)) | rng.getrandbits(bl - 1) | 1
    else:
        b = rng.getrandbits(rng.randint(1, 2048)) or 1
    if rng.random() < 0.5:
        b = -b
    if shape == "samebit":
        a = a if rng.random() < 0.5 else -a
    else:
        a = rand_signed(rng)
        if a == 0 and rng.random() < 0.5:
            a = b * rng.randint(1, 5)
    return a, b


# ---------------------------------------------------------------- phases
def phase_arith(rng, i):
    a, b = rand_signed(rng), rand_signed(rng)
    x, y = N(a), N(b)
    check(ival(x + y), a + b, "add", i)
    check(ival(x - y), a - b, "sub", i)
    check(ival(x * y), a * b, "mul", i)
    check(ival(x.square()), a * a, "square", i)
    check(ival(-x), -a, "neg", i)
    k = rng.randint(0, 70)
    check(ival(x << k), a << k, "shl", i)
    check(ival(x >> k), a >> k, "shr", i)


def phase_div(rng, i, shape=None):
    shape = shape or rng.choice(["rand", "rand", "pow2", "short",
                                 "samebit", "stopbit"])
    a, b = div_operands(rng, shape)
    x, y = N(a), N(b)
    qe, re_ = divrem_oracle(a, b)
    q, rr = x.divrem(y)
    check(ival(q), qe, "divrem", i)
    check(ival(rr), re_, "divrem-rem", i)
    fq, fr = divmod(x, y)
    eq, er = divmod(a, b)
    check(ival(fq), eq, "divmod-floor", i)
    check(ival(fr), er, "divmod-mod", i)
    # reflected forms
    rq, rr2 = divmod(a, y)
    check(ival(rq), eq, "divmod-r", i)
    bump("div-shape-" + shape)


def phase_bitwise(rng, i):
    a, b = rand_signed(rng), rand_signed(rng)
    x, y = N(a), N(b)
    check(ival(x & y), a & b, "and", i)
    check(ival(x | y), a | b, "or", i)
    check(ival(x ^ y), a ^ b, "xor", i)
    check(ival(~x), ~a, "not", i)
    k = rng.randint(0, 128)
    check(ival(x << k), a << k, "shl", i)
    check(ival(x >> k), a >> k, "shr", i)
    check(ival(y & x), b & a, "and-comm", i)


def phase_numbertheory(rng, i):
    a, b = rand_signed(rng, 512), rand_signed(rng, 512)
    x, y = N(a), N(b)
    check(ival(x.gcd(y)), math.gcd(a, b), "gcd", i)
    check(ival(x.lcm(y)), math.lcm(a, b), "lcm", i)
    e = rng.randint(0, 64)
    check(ival(x ** e), a ** e, "pow", i)
    n = rng.randint(0, 40)
    check(ival(N(n).factorial()), math.factorial(n), "factorial", i)
    check(ival(N(n).fibonacci()), fib_py(n), "fib", i)
    k = rng.randint(0, n + 5)
    exp = math.comb(n, k) if k <= n else 0
    check(ival(N(n).binomial(k)), exp, "binom", i)
    # zero operands
    check(ival(N(0).gcd(y)), math.gcd(0, b), "gcd-zero", i)
    check(ival(N(0).lcm(y)), math.lcm(0, b), "lcm-zero", i)
    check(ival(N(0) ** 0), 1, "pow-zero-zero", i)
    check(ival(N(-1) ** 0), 1, "pow-neg-exp0", i)


def phase_roots(rng, i):
    a = rng.getrandbits(rng.choice([8, 64, 256, 1024]))
    x = N(a)
    s, rr = x.sqrtrem()
    check(ival(s), math.isqrt(a), "sqrtrem", i)
    check(ival(rr), a - math.isqrt(a) ** 2, "sqrtrem-rem", i)
    n = rng.randint(1, 8)
    b = rand_signed(rng, 512)
    exp = rootrem_oracle(b, n)
    if exp is not None:
        rt, rm = N(b).rootrem(n)
        check(ival(rt), exp[0], "rootrem", i)
        check(ival(rm), exp[1], "rootrem-rem", i)
    # degree 1 and 0 edge values
    rt1, rm1 = N(b).rootrem(1)
    check((ival(rt1), ival(rm1)), (b, 0), "rootrem-deg1", i)
    rt0, rm0 = N(0).rootrem(5)
    check((ival(rt0), ival(rm0)), (0, 0), "rootrem-zero", i)


def phase_cmp_parse(rng, i):
    a, b = rand_signed(rng), rand_signed(rng)
    x, y = N(a), N(b)
    check_bool(x < y, a < b, "cmp-lt", i)
    check_bool(x > y, a > b, "cmp-gt", i)
    check_bool(x <= y, a <= b, "cmp-le", i)
    check_bool(x >= y, a >= b, "cmp-ge", i)
    check_bool(x == y, a == b, "cmp-eq", i)
    check_bool(N(a) == a, True, "cmp-int-eq", i)
    check_bool(N(a) != a, False, "cmp-int-ne", i)
    check(str(x), str(a), "format-str", i)
    check(ival(N(str(a))), a, "parse-roundtrip", i)
    check(ival(N(a)), a, "parse-int-ctor", i)
    check(repr(x), "BigInt('%s')" % a, "repr", i)
    check_bool(bool(x), a != 0, "bool", i)
    # invalid parses must raise ValueError
    for bad in ("", "abc", "1 2", "12.5", "1\x002", "--1", "1e5"):
        try:
            N(bad)
        except ValueError:
            bump("parse-invalid")
        else:
            fail("parse-invalid", (i, bad), "no error", "ValueError")


def phase_compound(rng, i):
    a, b, cc, d = (rand_signed(rng, 256) for _ in range(4))
    if d == 0:
        d = 7
    x, y, z, w = N(a), N(b), N(cc), N(d)
    exp = ((a * b + cc) // d) * (a - b) - (cc << 3) + (d >> 2)
    got = ((x * y + z) // w) * (x - y) - (z << 3) + (d >> 2)
    check(ival(got), exp, "compound", i)
    exp2 = -((a - b) * (cc + d)) // (a * a + 1)
    got2 = (-((x - y) * (z + w)) // (x.square() + 1))
    check(ival(got2), exp2, "compound-neg", i)


def phase_raw_abi(i):
    # Contract probes with valid handles only; every failure path is
    # rejected by the provider before any dereference (razryad.h rules).
    x = N(-123)
    n = c.c_size_t()
    buf = c.create_string_buffer(b"ABCDE")
    st = r._format(x._ptr, buf, 3, c.byref(n))
    check(st, 4, "raw-buffer-short", i)
    check(n.value, 4, "raw-buffer-len", i)
    check(buf.raw, b"ABCDE\0", "raw-buffer-no-partial-write", i)
    st = r._format(x._ptr, buf, 4, c.byref(n))
    check(st, 0, "raw-buffer-exact", i)
    # Decimal bytes exclude NUL: exactly 4 bytes written, buffer tail
    # (b"E\0") untouched - matches tests/abi.py semantics.
    check(buf.raw, b"-123E\0", "raw-buffer-exact-bytes", i)
    st = r._format(x._ptr, None, 0, c.byref(n))
    check((st, n.value), (0, 4), "raw-buffer-query", i)
    slot = r._P()
    st = r._parse(b"1\x002", 3, c.byref(slot))
    check(st, 1, "raw-parse-nul", i)
    check(slot.value, None, "raw-parse-slot-unchanged", i)
    st = r._apply(1, x._ptr, None, c.byref(r._P()), None)
    check(st, 1, "raw-binary-b-null", i)
    st = r._apply(8, x._ptr, x._ptr, c.byref(r._P()), None)
    check(st, 1, "raw-unary-b-set", i)
    # Keep explicit references even though the pointer now owns the allocation.
    b7 = N(-7)
    st = r._apply(4, x._ptr, b7._ptr, c.byref(slot), c.byref(slot))
    check(st, 1, "raw-second-equals-out", i)
    st = r._apply(99, x._ptr, x._ptr, c.byref(slot), None)
    check(st, 1, "raw-unknown-op", i)
    sent = N(42)
    z = N(0)
    slot2 = r._P(sent._ptr.value)
    st = r._apply(4, x._ptr, z._ptr, c.byref(slot2), c.byref(r._P()))
    check(st, 3, "raw-div-zero", i)
    check(slot2.value, sent._ptr.value, "raw-div-zero-slots-unchanged", i)
    r._release(None)
    bump("raw-abi", 16)


def edge_checks(i):
    """Upper-edge values 0..10000 and their rejections, once per run."""
    check(ival(N(SMALL_MAX).factorial()), math.factorial(SMALL_MAX),
          "edge-factorial", i)
    check(ival(N(SMALL_MAX).fibonacci()), fib_py(SMALL_MAX), "edge-fib", i)
    check(ival(N(SMALL_MAX).binomial(SMALL_MAX)), 1, "edge-binom-n", i)
    check(ival(N(SMALL_MAX - 1).binomial(SMALL_MAX)), 0, "edge-binom-kgt", i)
    check(ival(N(2) ** SMALL_MAX), 2 ** SMALL_MAX, "edge-pow-exp", i)
    check(ival(N(1) << SMALL_MAX), 1 << SMALL_MAX, "edge-shl", i)
    big = (1 << (2 * SMALL_MAX)) - 1
    check(ival(N(big) >> SMALL_MAX), big >> SMALL_MAX, "edge-shr", i)
    rt, rm = N(1 << 64).rootrem(SMALL_MAX)
    check((ival(rt), ival(rm)), (1, (1 << 64) - 1), "edge-rootrem-deg", i)
    rejects = [
        ("edge-rej-fact", lambda: N(SMALL_MAX + 1).factorial(), ValueError),
        ("edge-rej-fib", lambda: N(SMALL_MAX + 1).fibonacci(), ValueError),
        ("edge-rej-fact-neg", lambda: N(-1).factorial(), ValueError),
        ("edge-rej-fib-neg", lambda: N(-1).fibonacci(), ValueError),
        ("edge-rej-binom", lambda: N(SMALL_MAX + 1).binomial(1), ValueError),
        ("edge-rej-binom-neg-k", lambda: N(5).binomial(-1), ValueError),
        ("edge-rej-pow-exp", lambda: N(2) ** (SMALL_MAX + 1), ValueError),
        ("edge-rej-pow-neg-exp", lambda: N(2) ** -1, ValueError),
        ("edge-rej-shl", lambda: N(1) << (SMALL_MAX + 1), ValueError),
        ("edge-rej-shr", lambda: N(1) >> (SMALL_MAX + 1), ValueError),
        ("edge-rej-rootrem-deg0", lambda: N(1).rootrem(0), ValueError),
        ("edge-rej-rootrem-deg", lambda: N(1).rootrem(SMALL_MAX + 1),
         ValueError),
        ("edge-rej-rootrem-even-neg", lambda: N(-5).rootrem(2), ValueError),
        # The wrapper maps RZ_DIV_ZERO to ZeroDivisionError, not ValueError.
        ("edge-rej-div-zero", lambda: N(1).divrem(0), ZeroDivisionError),
        ("edge-rej-sqrt-neg", lambda: N(-1).sqrtrem(), ValueError),
    ]
    for name, fn, exc in rejects:
        try:
            fn()
        except exc:
            bump(name)
        else:
            fail(name, i, "no error", exc.__name__)


def lifetime_checks(i):
    """GC, copy/deepcopy, pickle and weakref lifetime behavior."""
    # 1. Churn: freed handles are reused; survivors stay valid.
    keep = [N(v) for v in (12345678901234567890, -987654321, 2 ** 256 + 1)]
    churn = [N(j * 7919 + 1) for j in range(200)]
    total = sum(ival(o) for o in churn)
    del churn
    gc.collect()
    check([ival(o) for o in keep],
          [12345678901234567890, -987654321, 2 ** 256 + 1],
          "lifetime-survivors", i)
    check(total, sum(j * 7919 + 1 for j in range(200)), "lifetime-churn", i)
    fresh = [N(j * 104729 + 3) for j in range(200)]
    check(sum(ival(o) for o in fresh),
          sum(j * 104729 + 3 for j in range(200)), "lifetime-reuse", i)
    del keep, fresh
    # 2. copy / deepcopy: independent handles, survive original's GC.
    x = N(55555555555555555555)
    c1, c2 = copy.copy(x), copy.deepcopy(x)
    del x
    gc.collect()
    check((ival(c1), ival(c2)), (55555555555555555555,) * 2,
          "lifetime-copy", i)
    check(ival(c1 * c2), 55555555555555555555 ** 2, "lifetime-copy-ops", i)
    # 3. pickle round-trip survives the original's GC.
    p = pickle.loads(pickle.dumps(c1))
    del c1, c2
    gc.collect()
    check(ival(p), 55555555555555555555, "lifetime-pickle", i)
    check(ival(p + N(1)), 55555555555555555556, "lifetime-pickle-ops", i)
    del p
    # 4. weakref finalization releases the native handle.
    y = N(7)
    wr = weakref.ref(y)
    del y
    gc.collect()
    check(wr(), None, "lifetime-weakref", i)
    # 5. Borrowed rhs across many ops, then GC; lhs stays valid.
    lhs = N(10 ** 30)
    rhs = N(3)
    for _ in range(50):
        lhs = lhs * rhs + lhs
    del rhs
    gc.collect()
    check(ival(lhs), 10 ** 30 * 4 ** 50, "lifetime-borrow", i)
    # 6. Interleaved live objects across rounds with GC between.
    objs = [N(k * 31 + 5) for k in range(64)]
    gc.collect()
    check(sum(ival(o) for o in objs), sum(k * 31 + 5 for k in range(64)),
          "lifetime-interleaved", i)
    del objs
    gc.collect()
    bump("lifetime", 6)


PHASES = 11


def main():
    global log_path, log_fh, cases_done
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=151)
    ap.add_argument("--count", type=int, default=CHUNK)
    ap.add_argument("--tag", default=os.path.basename(
        os.environ.get("RAZRYAD_LIBRARY", "lib")).replace("lib", "", 1)
        .replace(".so", "") or "hw")
    ap.add_argument("--log", help="optional append-only log")
    args = ap.parse_args()
    if args.count <= 0:
        sys.exit("--count must be positive")
    log_path = args.log
    log_fh = open(log_path, "a") if log_path else None
    rng = random.Random(args.seed)
    print("RZ-Q151 stress: seed=%d count=%d tag=%s lib=%s"
          % (args.seed, args.count, args.tag,
             os.environ["RAZRYAD_LIBRARY"]))
    edge_checks(0)
    lifetime_checks(0)
    cases_done = 0
    for start in range(0, args.count, CHUNK):
        stop = min(start + CHUNK, args.count)
        for i in range(start, stop):
            cases_done += 1
            kind = i % PHASES
            if kind == 0:
                phase_arith(rng, i)
            elif kind == 1:
                phase_div(rng, i)
            elif kind == 2:
                phase_bitwise(rng, i)
            elif kind == 3:
                phase_numbertheory(rng, i)
            elif kind == 4:
                phase_roots(rng, i)
            elif kind == 5:
                phase_cmp_parse(rng, i)
            elif kind == 6:
                phase_compound(rng, i)
            elif kind == 7:
                phase_raw_abi(i)
            elif kind == 8:
                phase_div(rng, i, shape="pow2")
            elif kind == 9:
                phase_div(rng, i, shape="samebit")
            elif kind == 10:
                phase_div(rng, i, shape="stopbit")
            if cases_done % 1000 == 0:
                gc.collect()
        # bounded chunk checkpoint
        top = sorted(op_counts.items(), key=lambda kv: -kv[1])[:6]
        log("CHUNK %s seed=%d cases=%d/%d ops=%d top=%s elapsed=%.1fs"
            % (args.tag, args.seed, cases_done, args.count,
               sum(op_counts.values()),
               ",".join("%s:%d" % kv for kv in top), time.time() - _t_start))
        print("chunk done: %d/%d cases, %d op checks"
              % (cases_done, args.count, sum(op_counts.values())))
    log("DONE %s seed=%d cases=%d opchecks=%d categories=%d elapsed=%.1fs"
        % (args.tag, args.seed, cases_done, sum(op_counts.values()),
           len(op_counts), time.time() - _t_start))
    print("ALL OK: %d cases, %d op checks, %d categories"
          % (cases_done, sum(op_counts.values()), len(op_counts)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
