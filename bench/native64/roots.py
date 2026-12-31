"""Paired integer root timings and optional profile generation."""
import random
import subprocess as sp
import sys
from pathlib import Path
from paired import compare, compile_cpp, ROOT, SRC, EXT


def insert(dst):
    p=dst/"cpp/razryad.hpp"
    s=p.read_text(encoding="utf-8")
    a=s.index("        std::vector<std::uint64_t> digits((bits-1)/degree/64")
    p.write_text(s[:a]+(SRC/"root.hpp").read_text()+s[a:],encoding="utf-8")
    p=dst/"rust/src/lib.rs"
    s=p.read_text(encoding="utf-8")
    a=s.index("        let high = (bits - 1) / degree as usize;")
    p.write_text(s[:a]+(SRC/"root.rs").read_text()+s[a:],encoding="utf-8")


def vectors():
    data={}
    rng=random.Random(154)
    for bits in (64,128,256,512,1024,2048,4096,8192):
        for k in (3,4,5,7,16,31,32,33,127):
            rows=[]
            for _ in range(4):
                a=(1<<(bits-1))|rng.getrandbits(bits-1)
                lo,hi=0,1<<((bits+k-1)//k)
                while hi-lo>1:
                    mid=(lo+hi)//2
                    if mid**k<=a:
                        lo=mid
                    else:
                        hi=mid
                rows.append((f"{a} 0 {k} 0",f"{lo} {a-lo**k}"))
            data["rootrem",bits,f"k{k}"]=rows
    return data


def build(dst):
    cpp=compile_cpp(dst,"cpp_timer")
    compile_cpp(dst,"replay",dst/"cpp/replay.cpp")
    target=dst/"target"
    sp.run(["cargo","build","--offline","--locked","--release","--lib","--examples",
            "--manifest-path",dst/"rust/Cargo.toml","--target-dir",target],check=True)
    rs=dst/("rs_timer"+EXT)
    sp.run(["rustc","-O","--edition=2021",SRC/"timer.rs","--extern",
            f"razryad={target}/release/librazryad.rlib","-o",rs],check=True)
    return cpp,rs


def prepare(dst):
    from accelerated import accelerated
    from lehmer import enable
    from division import insert_division
    from fast import fast_cpp
    from rust_division import apply_candidate
    accelerated(dst)
    enable(dst)
    insert_division(dst/"cpp/razryad.hpp")
    fast_cpp(dst)
    apply_candidate(dst)


if __name__=="__main__":
    if len(sys.argv)==2:
        dst=Path(sys.argv[1]).resolve()
        if not dst.is_relative_to((ROOT/"build").resolve()):
            raise ValueError("use a generated profile")
        insert(dst)
    else:
        dst=ROOT/"build/r154"/("win" if EXT else "linux")
        prepare(dst/"old")
        prepare(dst/"new")
        insert(dst/"new")
        before=build(dst/"old")
        after=build(dst/"new")
        for lang,a,b in zip(("cpp","rs"),before,after):
            compare({"trial":a,"newton":b},vectors(),dst/(lang+".csv"))
