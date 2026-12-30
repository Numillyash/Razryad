"""Verify every response and interleave paired W32/W64 benchmark runs."""
import csv
import math
import operator
import random
import sys
import subprocess
from build import OUT, EXT


def cube(a, _):
    lo, hi = 0, 1 << ((a.bit_length()+2)//3)
    while hi-lo>1:
        m = (lo+hi)//2
        if m**3 <= a:
            lo = m
        else:
            hi = m
    return lo, a-lo**3


def groups():
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(20000)
    rng = random.Random(140)
    ops = dict(add=operator.add, sub=operator.sub, mul=operator.mul, square=lambda a,b:a*a,
               gcd=math.gcd, lcm=math.lcm, divrem=divmod, pow=lambda a,b:a**5,
               cmp=lambda a,b:(a>b)-(a<b), neg=lambda a,b:-a,
               sqrtrem=lambda a,b:(math.isqrt(a),a-math.isqrt(a)**2), rootrem=cube,
               bit_and=operator.and_, bit_or=operator.or_, bit_xor=operator.xor,
               bit_not=lambda a,b:~a, shl=lambda a,b:a<<37, shr=lambda a,b:a>>37,
               parse=lambda a,b:a, format=lambda a,b:a)
    for bits in (64,128,256,512,1024,2048,4096,8192):
        def draw(n):
            return (1<<(n-1)) | rng.getrandbits(n-1)
        pairs = [(draw(bits),draw(bits)) for _ in range(16)]
        for op,fn in ops.items():
            data = pairs
            if op=="divrem":
                data = [(a,draw(bits//2)) for a,_ in pairs]
            if op=="rootrem":
                if bits>2048:
                    continue
                data = pairs[:4]
            k = {"pow":5,"rootrem":3,"shl":37,"shr":37}.get(op,0)
            rows = []
            for a,b in data:
                answer = fn(a,b)
                result = " ".join(map(str,answer)) if isinstance(answer,tuple) else str(answer)
                rows.append((f"{a} {b} {k} 0",result))
            yield (op,bits),rows
    a,b = 0,1
    for i in range(1001):
        if i in (100,1000):
            for op,val in (("factorial",math.factorial(i)),("fib",a),("binom",math.comb(i,i//2))):
                yield (op,i),[(f"0 0 {i} {i//2}",str(val))]
        a,b = b,a+b


def batch(exe, keys, data, counts):
    request = "".join(f"{key[0]} {len(data[key])} {counts[key]}\n" +
                      "".join(x+"\n" for x,_ in data[key]) for key in keys)
    result = iter(subprocess.check_output([exe],input=request.encode(),timeout=180).decode().splitlines())
    times = {}
    for key in keys:
        times[key] = int(next(result))
        for x,expected in data[key]:
            if next(result)!=expected:
                raise ValueError((exe,key,x[:60]))
    if next(result,None) is not None:
        raise ValueError("unexpected extra output")
    return times


def main():
    data = dict(groups())
    keys = list(data)
    engines = {(lang,w):OUT/f"w{w}"/(lang+EXT) for lang in ("cpp_timer","rs") for w in (32,64)}
    counts = {key:1 for key in keys}
    # Same repeat count in all variants, selected from the fastest pilot.
    for target in (100000,2500000):
        pilot = [batch(exe,keys,data,counts) for exe in engines.values()]
        counts = {k:min(100000,max(1,round(target*counts[k]/max(1,min(t[k] for t in pilot)))))
                  for k in keys}
    rng = random.Random(141)
    order = list(engines)
    with (OUT/"native.csv").open("w",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow("sample language width op bits_or_n inputs repetitions elapsed_ns".split())
        for sample in range(12):
            rng.shuffle(keys)
            for engine in order:
                times = batch(engines[engine],keys,data,counts)
                for k,ns in times.items():
                    writer.writerow([sample,*engine,*k,len(data[k]),counts[k],ns])
            order.append(order.pop(0))
            stream.flush()
    print(len(keys), "groups;",sum(map(len,data.values())),"answers per engine per round")


if __name__=="__main__":
    main()
