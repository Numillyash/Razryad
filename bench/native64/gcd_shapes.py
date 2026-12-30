"""Paired GCD checks on equal, skewed and structured W64 operands."""
import math
import random
from paired import compare, compile_cpp, ROOT, SRC, EXT
from lehmer import build


def groups():
    rng=random.Random(144)
    data={}
    for bits in (256,512,1024,2048,4096,8192):
        f,g=1,1
        while g.bit_length()<bits:
            f,g=g,f+g
        def exact(n):
            return 1<<(n-1) | rng.getrandbits(n-1)
        for i in range(12):
            a=exact(bits)
            b=exact(bits)
            k=bits//2
            factor=exact(k)
            pairs={
                "random":(a,b),
                "equal":(a,a),
                "near":(a,a-1),
                "skew":(a,exact(k)),
                "factor":(exact(k)*factor,exact(k)*factor),
                "trailing":(exact(k)<<k,exact(k)<<k),
                "fibonacci":(f,g),
            }
            f,g=g,f+g
            for name,(u,v) in pairs.items():
                data.setdefault(("gcd",bits,name),[]).append((f"{u} {v} 0 0",str(math.gcd(u,v))))
    return data


if __name__=="__main__":
    dst=ROOT/"build/r143"/("lehmer-win" if EXT else "lehmer-linux")
    build(dst)
    engines={"binary":compile_cpp(dst,"binary",flags=["-DRZ_BINARY_GCD"]),
             "lehmer":compile_cpp(dst,"lehmer")}
    compare(engines,groups(),dst/"shapes.csv")
