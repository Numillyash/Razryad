"""Immutable integers. Set RAZRYAD_LIBRARY before import to select a provider."""
import ctypes as c
import os
import sys
from pathlib import Path
from weakref import finalize

_P = c.c_void_p
_slot = c.POINTER(_P)
_path = os.environ.get("RAZRYAD_LIBRARY")
_lib = c.CDLL(str(Path(_path).resolve() if _path else Path(__file__).with_name(
    "razryad_cpp.dll" if os.name == "nt" else "librazryad_cpp.so")))


def _bind(name, result, *args):
    fn = getattr(_lib, "razryad_v1_" + name)
    fn.restype, fn.argtypes = result, args
    return fn


if _bind("version", c.c_uint32)() != 1:
    raise ImportError("Razryad ABI v1 required")
_parse = _bind("parse", c.c_int32, c.c_char_p, c.c_size_t, _slot)
_release = _bind("release", None, _P)
_format = _bind("format", c.c_int32, _P, _P, c.c_size_t, c.POINTER(c.c_size_t))
_apply = _bind("apply", c.c_int32, c.c_uint32, _P, _P, _slot, _slot)


# Pre-0.3 ABI v1 providers remain usable for their original operations.
try:
    _from_bytes = _bind("from_bytes", c.c_int32, c.c_char_p, c.c_size_t, _slot)
    _to_bytes = _bind("to_bytes", c.c_int32, _P, _P, c.c_size_t, c.POINTER(c.c_size_t))
except AttributeError:
    _from_bytes = _to_bytes = None


try:
    _decode = _bind("decode", c.c_int32, c.c_uint32, c.c_char_p, c.c_size_t, _slot)
    _encode = _bind("encode", c.c_int32, _P, c.c_uint32, c.c_size_t,
                    _P, c.c_size_t, c.POINTER(c.c_size_t))
except AttributeError:
    _decode = _encode = None


def _mode(byteorder, signed):
    if byteorder not in ("big", "little"):
        raise ValueError("expected big or little")
    return (2 if signed else 0) + (byteorder == "little")


def _check(status):
    if status:
        error = {1: ValueError, 2: ValueError, 3: ZeroDivisionError, 4: BufferError}
        raise error.get(status, RuntimeError)(f"Razryad status {status}")


class BigInt:
    __slots__ = ("_ptr", "__weakref__")
    __hash__ = None

    def __new__(cls, value=0):
        if isinstance(value, cls):
            return value
        if not isinstance(value, (str, int)):
            raise TypeError("expected str or int")
        if isinstance(value, int) and _from_bytes is not None:
            v = int(value)
            mag = abs(v)
            return cls.from_bytes(bytes([0 if not v else 1 if v > 0 else 255]) +
                                  mag.to_bytes((mag.bit_length()+7)//8, "big"))
        data = (str(int(value)) if isinstance(value, int) else value).encode("ascii")
        ptr = _P()
        _check(_parse(data, len(data), c.byref(ptr)))
        return cls._own(ptr)

    @classmethod
    def _own(cls, ptr):
        obj = object.__new__(cls)
        obj._ptr = ptr
        # A ctypes call may still hold the pointer after a temporary BigInt
        # has gone out of scope. Never retain the finalized pointer itself.
        finalize(ptr, _release, ptr.value)
        return obj

    def __str__(self):
        n = c.c_size_t()
        _check(_format(self._ptr, None, 0, c.byref(n)))
        buf = c.create_string_buffer(n.value)
        _check(_format(self._ptr, buf, n.value, c.byref(n)))
        return buf.raw.decode("ascii")

    def __repr__(self): return f"BigInt('{self}')"
    def __reduce__(self): return BigInt, (str(self),)

    @classmethod
    def from_bytes(cls, data):
        if _from_bytes is None:
            raise NotImplementedError("binary exchange requires Razryad 0.3+")
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("expected bytes, bytearray or memoryview")
        raw = bytes(data)
        ptr = _P()
        _check(_from_bytes(raw, len(raw), c.byref(ptr)))
        return cls._own(ptr)

    def to_bytes(self):
        if _to_bytes is None:
            raise NotImplementedError("binary exchange requires Razryad 0.3+")
        size = c.c_size_t()
        _check(_to_bytes(self._ptr, None, 0, c.byref(size)))
        buf = c.create_string_buffer(size.value)
        _check(_to_bytes(self._ptr, buf, size.value, c.byref(size)))
        return buf.raw

    @classmethod
    def _decode(cls, data, mode):
        if _decode is None:
            raise NotImplementedError("extended codec unavailable")
        ptr = _P()
        _check(_decode(mode, data, len(data), c.byref(ptr)))
        return cls._own(ptr)

    def _encode(self, mode, width):
        if _encode is None:
            raise NotImplementedError("extended codec unavailable")
        size = c.c_size_t()
        rc = _encode(self._ptr, mode, width, None, 0, c.byref(size))
        if rc == 2:
            raise OverflowError("integer does not fit encoding")
        _check(rc)
        buf = c.create_string_buffer(size.value)
        _check(_encode(self._ptr, mode, width, buf, size.value, c.byref(size)))
        return buf.raw

    @classmethod
    def from_raw(cls, data, byteorder="big", signed=False):
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("expected bytes, bytearray or memoryview")
        return cls._decode(bytes(data), _mode(byteorder, signed))

    def to_raw(self, length=None, byteorder="big", signed=False):
        if length is not None:
            if not isinstance(length, int):
                raise TypeError("length must be an integer")
            if not 0 < length <= sys.maxsize:
                raise ValueError("invalid length")
        return self._encode(_mode(byteorder, signed), length or 0)

    @classmethod
    def from_hex(cls, text):
        if not isinstance(text, str):
            raise TypeError("expected str")
        return cls._decode(text.encode("ascii"), 4)

    def to_hex(self):
        return self._encode(4, 0).decode("ascii")

    def __int__(self):
        if _to_bytes is None:
            return int(str(self))
        data = self.to_bytes()
        mag = int.from_bytes(data[1:], "big")
        return -mag if data[0] == 255 else mag
    def __bool__(self): return self != 0

    def _run(self, op, other=None):
        rhs = None if other is None else BigInt(other)
        x, y = _P(), _P()
        pair = op in (4, 10, 12)
        _check(_apply(op, self._ptr, None if rhs is None else rhs._ptr,
                      c.byref(x), c.byref(y) if pair else None))
        return (self._own(x), self._own(y)) if pair else self._own(x)

    def __add__(self, x): return self._run(1, x)
    __radd__ = __add__
    def __sub__(self, x): return self._run(2, x)
    def __rsub__(self, x): return BigInt(x) - self
    def __mul__(self, x): return self._run(3, x)
    __rmul__ = __mul__
    def divrem(self, x): return self._run(4, x)

    def __divmod__(self, x):
        x = BigInt(x)
        q, r = self.divrem(x)
        # Native remainder is nonnegative. Python follows the divisor sign.
        if x < 0 and r:
            return q - 1, r + x
        return q, r

    def __floordiv__(self, x): return divmod(self, x)[0]
    def __mod__(self, x): return divmod(self, x)[1]
    def __rdivmod__(self, x): return divmod(BigInt(x), self)
    def __rfloordiv__(self, x): return BigInt(x) // self
    def __rmod__(self, x): return BigInt(x) % self
    def gcd(self, x): return self._run(5, x)
    def lcm(self, x): return self._run(6, x)
    def __eq__(self, x):
        if not isinstance(x, (int, BigInt)):
            return NotImplemented
        return int(self._run(7, x)) == 0
    def __lt__(self, x): return int(self._run(7, x)) < 0
    def __le__(self, x): return int(self._run(7, x)) <= 0
    def __gt__(self, x): return int(self._run(7, x)) > 0
    def __ge__(self, x): return int(self._run(7, x)) >= 0
    def __neg__(self): return self._run(8)
    def square(self): return self._run(9)
    def sqrtrem(self): return self._run(10)
    def __pow__(self, x): return self._run(11, x)
    def rootrem(self, x): return self._run(12, x)
    def __and__(self, x): return self._run(13, x)
    __rand__ = __and__
    def __or__(self, x): return self._run(14, x)
    __ror__ = __or__
    def __xor__(self, x): return self._run(15, x)
    __rxor__ = __xor__
    def __invert__(self): return self._run(16)
    def __lshift__(self, x): return self._run(17, x)
    def __rshift__(self, x): return self._run(18, x)
    def factorial(self): return self._run(19)
    def fibonacci(self): return self._run(20)
    def binomial(self, k): return self._run(21, k)
