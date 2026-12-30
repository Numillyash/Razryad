"""One-level Toom and portable vs BMI2/ADX W64 leaves, isolated from production."""
import csv
import random
import subprocess as sp
from accelerated import accelerated, SRC
from build import ROOT, EXT

OUT=ROOT/"build/r142"/("windows" if EXT else "linux")


def build():
    accelerated(OUT)
    p=OUT/"cpp/razryad.hpp"
    # Same limit for both competing routes. Never force the schoolbook
    # fallback on the large baseline just because Toom has smaller pieces.
    s=p.read_text()
    assert s.count("n > 512 ||")==1
    p.write_text(s.replace("n > 512 ||","n > 2048 ||"))
    for name in ("portable","adx"):
        flags=["-DRAZRYAD_PORTABLE"] if name=="portable" else []
        sp.run(["g++","-std=c++17","-O3","-DNDEBUG",*flags,"-I",OUT/"cpp",
                SRC/"leaf.cpp","-o",OUT/(name+EXT)],check=True)


def words(x):
    n=(x.bit_length()+63)//64
    return " ".join(map(str,[n]+[(x>>(64*i)) & ((1<<64)-1) for i in range(n)]))


def row(a,b):
    return " ".join(map(words,(a,b,a*b)))+"\n"


def invoke(name,requests):
    results=sp.check_output([OUT/(name+EXT)],input=''.join(requests).encode(),timeout=180).splitlines()
    if int(results[0])!=int(name=="adx"):
        raise RuntimeError("expected BMI2 and ADX; do not report the fallback as assembly")
    if len(results)!=1+len(requests):
        raise ValueError("missing output")
    return list(map(int,results[1:]))


def verify():
    rng=random.Random(142)
    requests=[]
    for n in (1,7,8,9,16,24,31,32,47,48,49,63,64,65,96,128,255,256,512,1024,1536,2048):
        mask=(1<<(64*n))-1
        pairs=[(0,mask),(mask,mask),(mask-1,mask),(mask,1),(mask,mask>>64),
               (1<<(64*(n-1)),mask),(1<<(64*(n//3)),mask)]
        for i in range(128 if n<=256 else 16):
            pairs.append((rng.getrandbits(n*64),rng.getrandbits(64*(n if i%2 else rng.randint(1,n)))))
        data=''.join(row(a,b) for a,b in pairs)
        for mode in (0,1):
            requests.append(f"{len(pairs)} 0 {mode}\n"+data)
    for name in ("portable","adx"):
        invoke(name,requests)
    print(sum(int(x.split(' ',1)[0]) for x in requests),"verified per binary")


def measure():
    rng=random.Random(143)
    inputs={}
    for bits in (512,1024,1536,2048,3072,4096,6144,8192,12288,16384,24576,32768,49152,65536,98304,131072):
        def draw():
            return (1<<(bits-1))|rng.getrandbits(bits-1)
        inputs[bits]=''.join(row(draw(),draw()) for _ in range(8))
    configs=[(bits,mode) for bits in inputs for mode in (0,1)]
    counts={c:1 for c in configs}
    def batch(name):
        return invoke(name,[f"8 {counts[c]} {c[1]}\n"+inputs[c[0]] for c in configs])
    pilot=batch("portable")
    counts.update({c:max(1,round(2500000/max(ns,1))) for c,ns in zip(configs,pilot)})
    with (OUT/"leaf.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow("sample bits backend toom count repeats elapsed_ns".split())
        for i in range(12):
            rng.shuffle(configs)
            for name in (("portable","adx") if i%2==0 else ("adx","portable")):
                for c,t in zip(configs,batch(name)):
                    writer.writerow([i,c[0],name,c[1],8,counts[c],t])
    print(OUT/"leaf.csv")


if __name__=="__main__":
    build()
    verify()
    measure()
