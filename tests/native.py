"""Cross-check one or more native replay executables against Python integers."""
import argparse
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile


def pairs(count, rng):
    edges = [0, 1, -1]
    for k in (7, 8, 15, 16, 31, 32, 63, 64, 95, 96, 127, 128, 255, 256, 511):
        edges.extend(sign * ((1 << k) + d) for sign in (-1, 1) for d in (-1, 0, 1))
    # Force a near-exact multiple, including a Knuth D add-back case.
    for i in range(count):
        if i < len(edges)**2:
            yield edges[i // len(edges)], edges[i % len(edges)]
            continue
        n = rng.choice((31, 32, 33, 63, 64, 65, 128, 256, 512, 1024, 2048))
        m = rng.randint(1, n)
        a, b = rng.getrandbits(n), rng.getrandbits(m)
        kind = (i // 4) % 8
        if kind == 0:
            a = (1 << n) - 1
        elif kind == 1:
            a = (1 << n) | (1 << m) | 1
        elif kind == 2:
            a = b * rng.getrandbits(n - m + 1) + rng.choice((-1, 0, 1))
        elif kind == 3:
            b = a + rng.choice((-1, 0, 1))
        elif kind == 4:
            b = (1 << 95) + rng.randint(1, 65535)
            a = (b << 32) + b - 1
        elif kind == 5:
            b = rng.choice((0, 1, 2, 2**32 - 1, 2**32))
        yield (-a if i & 1 else a), (-b if i & 2 else b)


def cases(count, seed, signs):
    rng = random.Random(seed)
    if not signs:
        for v in json.loads(Path(__file__).with_name("integers.json").read_text()):
            yield " ".join([v["op"], *v["args"]]), v.get("error") or " ".join(v["result"])
        for s in ("-0", "000", "-0001", "00123", "-", "+1", "1a", "--3", "0x10"):
            yield "parse " + s, str(int(s)) if s.removeprefix("-").isdigit() else "invalid"
        yield "factorial 10001", "domain"
        yield "factorial junk", "invalid"
        yield "pow -1 10000", "1"
        yield "pow 2 10001", "domain"
        yield "pow 2 4294967296", "domain"
        yield "pow 3 junk", "invalid"
        for _ in range(2000):
            factor = rng.getrandbits(rng.randrange(1, 128))
            a = factor * rng.getrandbits(rng.randrange(1025)) * rng.choice((-1, 1))
            b = factor * rng.getrandbits(rng.randrange(1025)) * rng.choice((-1, 1))
            yield f"gcd {a} {b}", str(math.gcd(a, b))
            yield f"lcm {a} {b}", str(math.lcm(a, b))
            e = rng.randrange(13)
            yield f"pow {a} {e}", str(pow(a, e))
        for n in (1, 2, 12, 21, 64, 255, 1000, 10000):
            yield f"factorial {n}", str(math.factorial(n))
        for _ in range(500):
            x = rng.getrandbits(rng.randint(1, 1024))
            for n in (x*x - 1, x*x, x*x + 1):
                if n >= 0:
                    y = math.isqrt(n)
                    yield f"sqrtrem {n}", f"{y} {n-y*y}"
    for a, b in pairs(count, random.Random(seed)):
        expected = f"{a} {b} {(a>b)-(a<b)} {-a} {a+b} {a-b}"
        if not signs:
            r = a % abs(b) if b else 0
            qr = f"{(a-r)//b} {r}" if b else "division_by_zero"
            expected += f" {a*b} {qr}"
        yield f"all {a} {b}", expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("drivers", nargs="+", type=Path)
    parser.add_argument("--count", type=int, default=100000)
    parser.add_argument("--seed", type=int, default=126)
    parser.add_argument("--signs", action="store_true")
    args = parser.parse_args()
    if args.count < 1:
        parser.error("positive count required")
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(40000)  # 10000!
    with tempfile.TemporaryFile() as inputs, tempfile.TemporaryFile() as answers:
        for line, answer in cases(args.count, args.seed, args.signs):
            inputs.write((line + "\n").encode())
            answers.write((answer + "\n").encode())
        for driver in args.drivers:
            inputs.seek(0)
            answers.seek(0)
            with tempfile.TemporaryFile() as outputs:
                subprocess.run([driver.resolve()], stdin=inputs, stdout=outputs,
                               timeout=300, check=True)
                outputs.seek(0)
                inputs.seek(0)
                for i, expected in enumerate(answers, 1):
                    request = inputs.readline()
                    got = outputs.readline().replace(b"\r\n", b"\n")
                    if expected != got:
                        raise ValueError(f"{driver} #{i} {request!r}: "
                                         f"expected {expected[:160]!r}, got {got[:160]!r}")
                if outputs.read(1):
                    raise ValueError(f"{driver}: extra output")
                print(f"{driver}: {i} lines OK; pairs={args.count}, seed={args.seed}")


if __name__ == "__main__":
    main()
