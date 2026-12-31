"""Candidate vs original W64 division on matched inputs."""
import random
import subprocess as sp
from paired import compare, ROOT, SRC, EXT, groups
from profile_w64 import profile
from lehmer import enable


def apply_candidate(dst):
    p=dst/"rust/src/words.rs"
    s=p.read_text(encoding="utf-8")
    a=s.index("/// Nonzero divisor.")
    b=s.index("#[cfg(test)]",a)
    p.write_text(s[:a]+(SRC/"division.rs").read_text(encoding="utf-8")+"\n"+s[b:],encoding="utf-8")


def build(dst,fast):
    profile(dst)
    enable(dst)
    if fast:
        apply_candidate(dst)
    target=dst/"target"
    sp.run(["cargo","build","--offline","--locked","--release","--lib","--examples",
            "--manifest-path",dst/"rust/Cargo.toml","--target-dir",target],check=True)
    exe=dst/("timer"+EXT)
    sp.run(["rustc","-O","--edition=2021",SRC/"timer.rs","--extern",
            f"razryad={target}/release/librazryad.rlib","-o",exe],check=True)
    return exe


def divisions():
    data={k:v for k,v in groups() if k[0] in ("divrem","sqrtrem","lcm","format")}
    rng=random.Random(149)
    for bits in (128,512,2048,8192):
        for kind in ("single","power2","equal","norm","unnorm"):
            rows=[]
            for _ in range(16):
                a=(1<<(bits-1)) | rng.getrandbits(bits-1)
                b={"single":rng.getrandbits(63)+1,
                   "power2":1<<(bits//2-1),
                   "equal":(1<<(bits-1))|rng.getrandbits(bits-1),
                   "norm":(1<<(bits//2-1))|rng.getrandbits(bits//2-1),
                   "unnorm":(1<<(bits//2-20))|rng.getrandbits(bits//2-20)}[kind]
                if kind=="equal" and a<b:
                    a,b=b,a
                q,r=divmod(a,b)
                rows.append((f"{a} {b} 0 0",f"{q} {r}"))
            data["divrem",bits,kind]=rows
    return data


if __name__=="__main__":
    dst=ROOT/"build/r149"/("win" if EXT else "linux")
    drivers={name:build(dst/name,name=="new") for name in ("base","new")}
    compare(drivers,divisions(),dst/"div.csv")
