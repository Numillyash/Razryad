"""One provider per process. Use -I with an installed wheel, or set PYTHONPATH."""
import ctypes as c
import gc
import json
import math
import operator
import random
from pathlib import Path
import razryad as r
from razryad import BigInt as N

# Test release ordering without ever dereferencing an expired address.
def check_borrow():
    calls = []
    release = r._release
    def observe(address):
        calls.append(address)
        release(address)
    r._release = observe
    try:
        borrowed = N(123)._ptr
    finally:
        r._release = release
    address = borrowed.value
    gc.collect()
    assert not calls
    del borrowed
    gc.collect()
    assert calls == [address]


check_borrow()

# Raw failure semantics and non-NUL-terminated buffers.
x = N("-123")
n = c.c_size_t()
buf = c.create_string_buffer(b"ABCDE")
assert r._format(x._ptr, buf, 3, c.byref(n)) == 4 and n.value == 4
assert buf.raw == b"ABCDE\0"
assert r._format(x._ptr, buf, 4, c.byref(n)) == 0 and buf.raw == b"-123E\0"
slot = r._P(42)
other = r._P(43)
assert r._parse(b"1\x002", 3, c.byref(slot)) == 1
assert r._apply(4, x._ptr, x._ptr, c.byref(slot), c.byref(slot)) == 1
assert r._apply(99, x._ptr, x._ptr, c.byref(slot), None) == 1
zero = N()
assert r._apply(4, x._ptr, zero._ptr, c.byref(slot), c.byref(other)) == 3
assert (slot.value, other.value) == (42,43)
r._release(None)

ops = dict(add=operator.add, sub=operator.sub, mul=operator.mul, pow=operator.pow,
           divrem=N.divrem, square=N.square, sqrtrem=N.sqrtrem, gcd=N.gcd,
           lcm=N.lcm, factorial=N.factorial)
for row in json.loads(Path(__file__).with_name("integers.json").read_text()):
    try:
        value = ops[row["op"]](*map(N, row["args"]))
    except (ValueError, ZeroDivisionError) as err:
        assert row["error"] == ("domain" if isinstance(err, ValueError) else "division_by_zero")
    else:
        values = value if isinstance(value, tuple) else (value,)
        assert list(map(str, values)) == row["result"]
assert N(100).fibonacci() == 354224848179261915075
assert N(52).binomial(5) == 2598960
assert N(-30).rootrem(3) == (-3,-3)
assert 1 + x == -122 and 3 - x == 126 and 2*x == -246
assert divmod(-7,N(-3)) == (2,-1)
assert N(0) == 0 and not N(0)
rng = random.Random(134)
for i in range(1000):
    a = rng.getrandbits(rng.randint(1,1024)) * (-1 if i&1 else 1)
    b = (rng.getrandbits(rng.randint(1,512)) or 1) * (-1 if i&2 else 1)
    x,y = N(a), N(b)
    assert (x < y) == (a < b)
    assert (x+y,x-y,x*y,-x) == (a+b,a-b,a*b,-a)
    assert divmod(x,y) == divmod(a,b)
    assert (x&y,x|y,x^y,~x,x<<33,x>>33) == (a&b,a|b,a^b,~a,a<<33,a>>33)
    assert x.gcd(y) == math.gcd(a,b) and x.lcm(y) == math.lcm(a,b)
print("ABI + Python OK:", r._lib._name)
