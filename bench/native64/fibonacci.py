"""Specialize the high index prefix and compute one final Fibonacci value."""
from decimal_profile import insert as decimal
from roots import prepare, insert as roots, build, SRC, ROOT, EXT
from combinations import insert as binom
from paired import compare
import subprocess as sp
from pathlib import Path
import sys


def insert(dst):
    for file,name,start,end in (
        ("cpp/razryad.hpp","fib.hpp","    static BigInt fibonacci(","    static BigInt factorial("),
        ("rust/src/lib.rs","fib.rs","    pub fn fibonacci(","    /// n! for")):
        p=dst/file
        s=p.read_text(encoding="utf-8")
        a=s.index(start)
        b=s.index(end,a)
        p.write_text(s[:a]+(SRC/name).read_text(encoding="utf-8")+"\n"+s[b:],encoding="utf-8")


def verify(dst):
    cases={}
    a,b=0,1
    for i in range(10001):
        cases[i]=str(a)
        a,b=b,a+b
    request="".join(f"fib {n}\n" for n in cases)
    for exe in (dst/("replay"+EXT),dst/"target/release/examples"/("replay"+EXT)):
        output=sp.check_output([exe],input=request.encode(),timeout=180)
        for i,got in enumerate(output.decode().splitlines()):
            if cases[i]!=got:
                raise ValueError((exe,i))
        if len(output.splitlines())!=len(cases):
            raise ValueError("missing output")
        print(exe,"10001 terms OK")
    return {("fib",n):[(f"0 0 {n} 0",cases[n])]
            for n in (0,1,16,63,92,93,94,100,184,185,186,500,1000,2000,5000,10000)}


if __name__=="__main__":
    if len(sys.argv)==2:
        dst=Path(sys.argv[1]).resolve()
        if not dst.is_relative_to((ROOT/"build").resolve()):
            raise ValueError("use a generated profile")
        insert(dst)
    else:
        dst=ROOT/"build/r158"/("win" if EXT else "linux")
        for stage in ("old","new"):
            for fn in (prepare,roots,binom,decimal):
                fn(dst/stage)
        insert(dst/"new")
        before=build(dst/"old")
        after=build(dst/"new")
        data=verify(dst/"new")
        for lang,a,b in zip(("cpp","rs"),before,after):
            compare({"old":a,"new":b},data,dst/(lang+".csv"))
