"""Windows/Linux x86-64. No dependencies other than Python, GCC, cargo and rustc."""
import csv
import os
from pathlib import Path
import random
import subprocess as sp
import sys

ROOT=Path(__file__).resolve().parents[2]
os.chdir(ROOT)
OUT=ROOT/"build/r139"
SRC=ROOT/"bench/desktop"
EXE=".exe" if os.name=="nt" else ""
DRIVERS={k:OUT/(k+EXE) for k in ("cpp","rs")}


def build():
    OUT.mkdir(exist_ok=True,parents=True)
    sp.run(["g++","-std=c++17","-O3","-DNDEBUG","-Wall","-Wextra",SRC/"driver.cpp",
            "-o",DRIVERS["cpp"]],check=True)
    sp.run(["cargo","build","--manifest-path","rust/Cargo.toml","--offline",
            "--locked","--release","--target-dir",OUT],check=True)
    sp.run(["rustc","--edition=2021","-O","--extern",f"razryad={OUT}/release/librazryad.rlib",
            SRC/"driver.rs","-o",DRIVERS["rs"]],check=True)


def vector(a,b,bits):
    d=bits//4
    return f"{a:0{d}x} {b:0{d}x} {a*b:0{2*d}x}\n"


def invoke(lang,request,expected):
    p=sp.run([DRIVERS[lang]],input=request.encode(),stdout=sp.PIPE,check=True,timeout=180)
    values=list(map(int,p.stdout.splitlines()))
    if len(values)!=expected:
        raise ValueError((lang,len(values),expected))
    return values


def check():
    rng=random.Random(139)
    total=0
    for bits in (64,128,192,256,320,512,768,1024,1536,2048,3072,4096,8192,16384):
        count=10000 if bits<=2048 else 512
        mask=(1<<bits)-1
        half=(1<<(bits//2))-1
        edge=[0,1,half,half+1,mask-half,mask-1,mask]
        rows=[vector(a,b,bits) for a in edge for b in edge]
        rows.extend(vector(rng.getrandbits(bits),rng.getrandbits(bits),bits)
                    for _ in range(count-len(rows)))
        for w in (32,64):
            n=bits//w
            groups=[]
            for i in range(0,count,64):
                batch=rows[i:i+64]
                leaf=1<<(i//64 % n.bit_length())
                groups.append(f"{w} {n} {leaf} {len(batch)} 0 0\n"+''.join(batch))
            for lang in DRIVERS:
                invoke(lang,''.join(groups),len(groups))
        total+=count
    print(total,"per language and width; full Python products OK",flush=True)


def sweep():
    rng=random.Random(1390)
    configs=[]
    corpus={}
    for bits in (256,512,1024,1536,2048,3072,4096,6144,8192,12288,16384):
        high=1<<(bits-1)
        corpus[bits]=''.join(vector(high|rng.getrandbits(bits-1),high|rng.getrandbits(bits-1),bits)
                             for _ in range(16))
        reps=max(1,round(4200000/(16*(50+(bits/32)**2))))
        configs.append((bits,32,bits//32,2,reps))
        for w in (32,64):
            n=bits//w
            reps=max(1,round(4200000/(16*(50+n*n))))
            while n>=4:
                for mode in (0,1,3 if w==32 else 4):
                    configs.append((bits,w,n,mode,reps))
                if n%2: break
                n//=2
    with (OUT/"timings.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow("sample language bits width leaf mode repetitions elapsed_ns".split())
        for sample in range(10):
            rng.shuffle(configs)
            request=''.join(f"{w} {bits//(32 if mode>=2 else w)} {leaf} 16 {reps} {mode}\n"+corpus[bits]
                            for bits,w,leaf,mode,reps in configs)
            for lang in (list(DRIVERS) if sample%2==0 else list(reversed(DRIVERS))):
                times=invoke(lang,request,len(configs))
                for config,ns in zip(configs,times):
                    writer.writerow([sample,lang,*config,ns])
            f.flush()
    print(OUT/"timings.csv")


if __name__=="__main__":
    build()
    check()
    sweep()
