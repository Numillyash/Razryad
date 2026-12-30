"""Paired multiplication runs on the input objects, including all allocations."""
import csv
import random
import subprocess as sp
import sys
from auto import OUT, EXT, ROOT


def groups():
    rng = random.Random(141)
    for n in (16,24,32,47,48,49,63,64,65,80,95,96,97,128,192,256,512):
        for m in ([n,n-1,n-n//16,n-n//16-1,n//2] if n in (64,96,128,256) else [n]):
            def draw(k):
                return (1<<(k*64-1)) | rng.getrandbits(k*64-1)
            yield (n,m),[(draw(n),draw(m)) for _ in range(8)]


def batch(exe, keys, data, counts):
    request = "".join(f"mul {len(data[k])} {counts[k]}\n"+
                      "".join(f"{a} {b}\n" for a,b in data[k]) for k in keys)
    rows=iter(sp.check_output([exe],input=request.encode(),timeout=180).splitlines())
    times={}
    for k in keys:
        times[k]=int(next(rows))
        for a,b in data[k]:
            if next(rows)!=str(a*b).encode():
                raise ValueError((exe,k))
    if next(rows,None) is not None:
        raise ValueError("unexpected extra result")
    return times


def main():
    if hasattr(sys,"set_int_max_str_digits"):
        sys.set_int_max_str_digits(30000)
    engines={}
    for name in ("w32","school","auto"):
        engines["cpp_"+name]=OUT/name/("timer"+EXT)
        engines["rust_"+name]=OUT/name/"target/release/examples"/("timing"+EXT)
    platform="windows" if EXT else "linux"
    if not EXT:
        engines["gmp"]=OUT/"gmp"
        sp.run(["g++","-std=c++17","-O3","-DNDEBUG",ROOT/"bench/gmp.cpp",
                "-lgmpxx","-lgmp","-o",engines["gmp"]],check=True)
    data=dict(groups())
    # Same repeat count in all variants. Keep the 32K-bit case bounded.
    counts={k:max(2,round(3000000/(8*(50+k[0]*k[1])))) for k in data}
    order=list(engines)
    keys=list(data)
    rng=random.Random(142)
    with (OUT/(platform+".csv")).open("w",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow("sample engine bits_a bits_b count repeats elapsed_ns".split())
        for sample in range(2*len(order)):
            rng.shuffle(keys)
            for name in order:
                for k,ns in batch(engines[name],keys,data,counts).items():
                    writer.writerow([sample,name,k[0]*64,k[1]*64,len(data[k]),counts[k],ns])
            order.append(order.pop(0))
            stream.flush()
    print(platform,len(data),"shapes",len(order),"engines",2*len(order),"rounds")


if __name__=="__main__":
    main()
