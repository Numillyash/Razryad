"""Independent check of contract examples, not of a Razryad implementation."""
import json
import math
import operator
from pathlib import Path


def reference(op, a, b=None):
    if op == "pow" and not 0 <= b <= 10000:
        return {"error": "domain"}
    if op in ("factorial", "sqrtrem") and a < 0:
        return {"error": "domain"}
    if op == "square":
        values = [a*a]
    elif op == "divrem":
        if not b:
            return {"error": "division_by_zero"}
        r = a % abs(b)
        values = [(a - r) // b, r]
    elif op == "sqrtrem":
        s = math.isqrt(a)
        values = [s, a - s*s]
    elif op == "factorial":
        values = [math.factorial(a)]
    else:
        binary = {"add": operator.add, "sub": operator.sub, "mul": operator.mul,
                  "pow": pow, "gcd": math.gcd, "lcm": math.lcm}
        values = [binary[op](a, b)]
    return {"result": list(map(str, values))}


rows = json.loads(Path(__file__).with_name("integers.json").read_text(encoding="utf-8"))
if not rows:
    raise ValueError("Empty contract")
for i, row in enumerate(rows, 1):
    op, args = row["op"], row["args"]
    if not all(isinstance(s, str) and str(int(s)) == s for s in args):
        raise ValueError(f"Noncanonical input at {i}")
    expected = {"op": op, "args": args, **reference(op, *map(int, args))}
    if expected != row:
        raise ValueError(f"Incorrect example at {i}: {op}")
print(f"Verified {len(rows)} contract examples")
