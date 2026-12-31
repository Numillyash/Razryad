"""Specialize W64 decimal I/O with 19-digit chunks and in-place operations."""
import sys
from pathlib import Path
from roots import prepare, insert as roots, build, SRC, ROOT, EXT
from combinations import insert as binom
from paired import compare, groups


def insert(dst):
    for file,name,start,end in (
        ("cpp/razryad.hpp","decimal.hpp","    static std::optional<BigUint> parse(","    int compare(const BigUint"),
        ("rust/src/lib.rs","decimal.rs","    pub fn parse(","    pub fn cmp_words(")):
        p=dst/file
        s=p.read_text(encoding="utf-8").replace("const BASE: u128 = 1_000_000_000;","")
        a=s.index(start)
        b=s.index(end,a)
        p.write_text(s[:a]+(SRC/name).read_text(encoding="utf-8")+"\n"+s[b:],encoding="utf-8")


if __name__=="__main__":
    if len(sys.argv)==2:
        dst=Path(sys.argv[1]).resolve()
        if not dst.is_relative_to((ROOT/"build").resolve()):
            raise ValueError("use a generated profile")
        insert(dst)
    else:
        dst=ROOT/"build/r157"/("win" if EXT else "linux")
        for stage in ("old","new"):
            prepare(dst/stage)
            roots(dst/stage)
            binom(dst/stage)
        insert(dst/"new")
        before=build(dst/"old")
        after=build(dst/"new")
        data={k:v for k,v in groups() if k[0] in ("parse","format")}
        for lang,a,b in zip(("cpp","rs"),before,after):
            compare({"old":a,"new":b},data,dst/(lang+".csv"))
