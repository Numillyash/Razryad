"""Paired binomial benchmarks. Inputs (n,k); CSV field bits holds n."""
from roots import prepare, insert as roots, build, SRC, ROOT, EXT
from paired import compare
import math
import sys
from pathlib import Path


def insert(dst):
    for file,name,marker in (("cpp/razryad.hpp","binom.hpp","        k = std::min(k, n-k);"),
                             ("rust/src/lib.rs","binom.rs","        let k = k.min(n - k);")):
        p=dst/file
        s=p.read_text(encoding="utf-8")
        if s.count(marker)!=1:
            raise ValueError(f"unexpected binomial: {file}")
        s=s.replace(marker,marker+"\n"+(SRC/name).read_text(encoding="utf-8"))
        p.write_text(s,encoding="utf-8")


def cases():
    rows={}
    for n in (128,256,512,1000,1024,1025,2048,5000,10000):
        for k in sorted({3,63,64,95,96,249,250,n//2}):
            if k<=n//2:
                rows["binom",n,f"k{k}"]=[(f"0 0 {n} {k}",str(math.comb(n,k)))]
    return rows


if __name__=="__main__":
    if len(sys.argv)==2:
        dst=Path(sys.argv[1]).resolve()
        if not dst.is_relative_to((ROOT/"build").resolve()):
            raise ValueError("use a generated profile")
        insert(dst)
    else:
        dst=ROOT/"build/r156"/("win" if EXT else "linux")
        for stage in ("old","new"):
            prepare(dst/stage)
            roots(dst/stage)
        insert(dst/"new")
        before=build(dst/"old")
        after=build(dst/"new")
        for lang,a,b in zip(("cpp","rs"),before,after):
            compare({"incremental":a,"sieve":b},cases(),dst/(lang+".csv"))
