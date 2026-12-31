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

def _bz_encode(v):
    if v == 0:
        return b"\x00"
    mag = abs(v)
    return (b"\x01" if v > 0 else b"\xff") + mag.to_bytes(
        (mag.bit_length() + 7) // 8, "big")

def _bz_round(v):
    enc = _bz_encode(v)
    n = N(v)
    assert str(n) == str(v)
    got = N(str(v)).to_bytes()
    assert got == enc, (v, got.hex(), enc.hex())
    back_obj = N.from_bytes(enc)
    assert str(back_obj) == str(v)
    back = int(back_obj)
    assert back == v, (v, back)
    assert _bz_encode(back) == enc, (v, "not canonical")

# Boundaries: zero, +-1, every byte-boundary magnitude, powers of two,
# 64/128/256-bit edges, and 8192-bit extremes (both signs).
_bounds = [0, 1, -1, 2, -2, 3, -3, 127, -127, 128, -128, 255, -255,
           256, -256, 65535, -65535, 65536, -65536,
           (1 << 63) - 1, -(1 << 63), 1 << 63, (1 << 64) - 1, -(1 << 64),
           1 << 64, (1 << 128) - 1, 1 << 128, (1 << 255), -(1 << 255),
           (1 << 256) - 1, 1 << 256, (1 << 8191), -(1 << 8191),
           (1 << 8192) - 1, -((1 << 8192) - 1), 1 << 8192,
           -((1 << 8192) >> 1), (1 << 8192) - 2, -((1 << 8192) - 2)]
for _v in _bounds:
    _bz_round(_v)

# Malformed inputs must raise ValueError from N.from_bytes.
# NB: magnitudes with a leading zero byte are the only extra malformed
# shape; e.g. b'\x01\x01\x00' is the VALID form of +256, not malformed.
_bad = [b"", b"\x00\x00", b"\x00\x05", b"\x01", b"\xff", b"\x01\x00",
        b"\xff\x00", b"\x02\x01", b"\xfe\x01", b"\x01\x00\x05",
        b"\xff\x00\x01", b"\x01\x00\x00\x02"]
for _b in _bad:
    try:
        N.from_bytes(_b)
    except ValueError:
        pass
    else:
        raise AssertionError(("from_bytes accepted malformed", _b))

# Random round-trips up to 8192 bits, all signs, deterministic seed 186.
# ~1500 cases total (boundaries + malformed + random).
_rng = random.Random(186)
_cases = len(_bounds) + len(_bad)
while _cases < 1500:
    bits = _rng.randint(1, 8192)
    v = _rng.getrandbits(bits)
    if _rng.getrandbits(1):
        v = -v
    _bz_round(v)
    _cases += 1
assert _cases == 1500
large = -(1 << 65536) + 1
assert int(N.from_bytes(N(large).to_bytes())) == large


def _raw_oracle(v, length, byteorder, signed):
    # Expected bytes, or raise OverflowError to signal the API must too.
    if length is not None:
        return v.to_bytes(length, byteorder, signed=signed)
    if not signed and v < 0:
        raise OverflowError("negative unsigned")
    n = 1
    while True:                      # minimal nonempty width
        try:
            return v.to_bytes(n, byteorder, signed=signed)
        except OverflowError:
            n += 1

def _raw_round(v):
    # unsigned minimal + padded widths, little-endian, signed, and hex.
    if v >= 0:
        u = N(v).to_raw()
        assert u == _raw_oracle(v, None, "big", False), (v, u.hex())
        assert int(N.from_raw(u)) == v, (v, "unsigned roundtrip")
        for width in (len(u), len(u) + 1, len(u) + 3):
            p = N(v).to_raw(length=width)
            assert p == _raw_oracle(v, width, "big", False), (v, width)
            assert int(N.from_raw(p)) == v, (v, "padded roundtrip")
        le = N(v).to_raw(byteorder="little")
        assert le == _raw_oracle(v, None, "little", False), (v, "little")
        assert int(N.from_raw(le, byteorder="little")) == v, (v, "little rt")
    s = N(v).to_raw(signed=True)
    assert s == _raw_oracle(v, None, "big", True), (v, s.hex())
    assert int(N.from_raw(s, signed=True)) == v, (v, "signed roundtrip")
    for order in ("little", "big"):
        for width in (len(s), len(s)+3):
            data = N(v).to_raw(width, order, signed=True)
            assert data == v.to_bytes(width, order, signed=True)
            assert int(N.from_raw(data, order, signed=True)) == v
    h = N(v).to_hex()
    assert h == format(v, "x"), (v, h)
    assert int(N.from_hex(h)) == v, (v, "hex roundtrip")

# Negative unsigned to_raw must raise OverflowError.
for _v in (-1, -255, -(1 << 64), -(1 << 200)):
    try:
        N(_v).to_raw()
    except OverflowError:
        pass
    else:
        raise AssertionError(("negative unsigned accepted", _v))

# Explicit length too small (or negative unsigned) must raise OverflowError.
def _raw_overflow(v, length, signed):
    try:
        N(v).to_raw(length=length, signed=signed)
    except OverflowError:
        return
    raise AssertionError(("no OverflowError", v, length, signed))
_raw_overflow(256, 1, False)          # needs 2 bytes unsigned
_raw_overflow(1 << 64, 8, False)      # needs 9 bytes unsigned
_raw_overflow(128, 1, True)           # 128 > 127 max signed 1-byte
_raw_overflow(-129, 1, True)          # -129 < -128 min signed 1-byte
_raw_overflow(1 << 63, 8, True)       # 2^63 > 2^63-1 max signed 8-byte
_raw_overflow(-(1 << 63) - 1, 8, True)  # < -2^63 min signed 8-byte
# Sanity: the two's-complement minimums below DO fit (no OverflowError).
for _v, _len in ((-(1 << 7), 1), (-(1 << 8), 2), (-(1 << 15), 2)):
    assert N(_v).to_raw(length=_len, signed=True) == \
        _raw_oracle(_v, _len, "big", True), (_v, _len)
# from_raw empty data must raise ValueError.
try:
    N.from_raw(b"")
except ValueError:
    pass
else:
    raise AssertionError("from_raw accepted empty")

# from_hex malformed inputs must raise ValueError.
for _t in ("", "-", "0x", "zz", "0xzz", "ff gg", "12.3", "0x 1", "--ff", "0xffffg"):
    try:
        N.from_hex(_t)
    except ValueError:
        pass
    else:
        raise AssertionError(("from_hex accepted malformed", _t))

# Boundary values: zero, +-1, byte boundaries, signed extremes, 8..4096-bit
# powers of two and near-extremes, both signs.
_bounds = [0, 1, -1, 2, -2, 3, -3, 127, -127, 128, -128, 255, -255,
           256, -256, 65535, -65535, 65536, -65536,
           (1 << 63) - 1, -(1 << 63), 1 << 63, (1 << 64) - 1, -(1 << 64),
           1 << 64, (1 << 127), -(1 << 127) - 1, (1 << 128) - 1, 1 << 128,
           (1 << 255), -(1 << 255), (1 << 256) - 1, 1 << 256,
           (1 << 511), -(1 << 511), (1 << 512) - 1, 1 << 512,
           (1 << 1023), -(1 << 1023), (1 << 1024) - 1, 1 << 1024,
           (1 << 2047), -(1 << 2047), (1 << 2048) - 1, 1 << 2048,
           (1 << 4095), -(1 << 4095), (1 << 4096) - 1, -((1 << 4096) - 1)]
for _v in _bounds:
    _raw_round(_v)

# Random round-trips up to 4096 bits, all signs, deterministic seed 187.
# ~500 numbers total (boundaries + random).
_rng = random.Random(187)
_count = len(_bounds)
while _count < 500:
    bits = _rng.randint(1, 4096)
    v = _rng.getrandbits(bits)
    if _rng.getrandbits(1):
        v = -v
    _raw_round(v)
    _count += 1
assert _count == 500
print("RZ-Q187 raw + hex OK:", _count, "numbers")
assert N.from_hex('-0X00Ff') == -255 and N.from_hex('-0').to_hex() == '0'
