"""Executable design check, not a benchmark of either native library."""
from random import Random


def check(x, w):
    # Minimal whole-word fields. Sign metadata for SM is not counted here.
    size = w // 8
    mag = abs(x)
    sm = mag.to_bytes((mag.bit_length()+w-1)//w*size, "little")
    signed_bits = (x if x >= 0 else ~x).bit_length()+1
    tc = x.to_bytes((signed_bits+w-1)//w*size, "little", signed=True)
    if int.from_bytes(tc, "little", signed=True) != x:
        raise ValueError(("TC", x, w))
    if int.from_bytes(sm, "little") * (-1 if x < 0 else 1) != x:
        raise ValueError(("SM", x, w))
    if len(tc) > size and int.from_bytes(tc[:-size], "little", signed=True) == x:
        raise ValueError(("redundant sign", x, w))
    if sm and not any(sm[-size:]):
        raise ValueError(("redundant magnitude", x, w))
    return len(tc) > len(sm)


rng = Random(126)
for width in (8, 16, 32, 64):
    for k in range(1, 10):
        for power in (k*width-1, k*width):
            for delta in (-1, 0, 1):
                for sign in (-1, 1):
                    check(sign*((1 << power)+delta), width)
    check(0, width)
    # Same 256-bit magnitude sample for each width.
    rng.seed(126)
    extra = sum(check(rng.getrandbits(256)*sign, width)
                for _ in range(50000) for sign in (-1, 1))
    print(f"W{width}: 100000 samples; extra TC word: {extra}")
