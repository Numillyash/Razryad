"""Linux WSL: compare all 21 operations plus decimal conversion on identical inputs."""
import csv
import random
import statistics
import subprocess as sp
import sys
from pathlib import Path
from build import SRC, ROOT
from run import groups, batch

OUT=ROOT/"build/r152"
source=ROOT/"build/linux/fast/source"


def build():
    if not (source/"cpp/submul.hpp").is_file():
        raise RuntimeError("run python3 -B abi/build.py --fast first")
    OUT.mkdir(exist_ok=True,parents=True)
    sp.run(["g++","-O3","-DNDEBUG","-std=c++17","-I",source/"cpp",SRC/"timer.cpp",
            "-o",OUT/"cpp"],check=True)
    sp.run(["g++","-O3","-DNDEBUG","-std=c++17",SRC/"timer_gmp.cpp",
            "-lgmpxx","-lgmp","-o",OUT/"gmp"],check=True)
    sp.run(["cargo","build","--offline","--locked","--lib","--release",
            "--manifest-path",source/"rust/Cargo.toml","--target-dir",OUT/"target"],check=True)
    sp.run(["rustc","-O","--edition=2021",SRC/"timer.rs","--extern",
            f"razryad={OUT}/target/release/librazryad.rlib","-o",OUT/"rust"],check=True)


def run():
    data=dict(groups())
    keys=list(data)
    engines=["cpp","rust","gmp"]
    counts={}
    for name in engines:
        reps={key:1 for key in keys}
        for target in (100000,500000,4000000):
            pilot=batch(OUT/name,keys,data,reps)
            reps={k:min(200000,max(1,round(target*reps[k]/max(1,pilot[k])))) for k in keys}
        counts[name]=reps
    rng=random.Random(152)
    path=OUT/"all.csv"
    with path.open("w",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow("sample engine op bits_or_n count repeats elapsed_ns".split())
        for sample in range(18):
            rng.shuffle(keys)
            for name in engines:
                times=batch(OUT/name,keys,data,counts[name])
                for k,ns in times.items():
                    writer.writerow([sample,name,*k,len(data[k]),counts[name][k],ns])
            engines.append(engines.pop(0))
            stream.flush()
    return path


def summary(path):
    data={}
    with path.open() as stream:
        for r in csv.DictReader(stream):
            values=data.setdefault((r["op"],int(r["bits_or_n"])),{})
            key=r["engine"],int(r["sample"])
            n=int(r["count"])*int(r["repeats"])
            t=int(r["elapsed_ns"])
            if key in values or n<=0 or t<=0:
                raise ValueError(r)
            values[key]=t/n
    if set(data)!=set(dict(groups())):
        raise ValueError("unexpected set of groups")
    print("|op|bits/n|C++ ns|Rust ns|GMP ns|C++/GMP|Rust/GMP|")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for (op,bits),values in sorted(data.items()):
        if len(values)!=54:
            raise ValueError((op,bits))
        a,b,g=[statistics.median(values[name,i] for i in range(18))
               for name in ("cpp","rust","gmp")]
        print(f"|{op}|{bits}|{a:.2f}|{b:.2f}|{g:.2f}|{a/g:.2f}|{b/g:.2f}|")


if __name__=="__main__":
    if len(sys.argv)==2:
        summary(Path(sys.argv[1]))
    else:
        build()
        summary(run())
