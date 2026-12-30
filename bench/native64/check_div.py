"""Structured cases for DIVQ, including the saturated Knuth digit."""
import random
import sys
import subprocess
from pathlib import Path


def cases():
    rng=random.Random(143)
    B=1<<64
    for n in (1,2,3,4,8,16,32,64):
        for top in (1,2,1<<31,(B>>1)-1,B>>1,B-2,B-1):
            for low in (0,1,B**(n-1)-1,rng.getrandbits(64*(n-1))):
                b=top*B**(n-1)+low
                for q in (0,1,2,B-2,B-1,B,B+1,B**2-1):
                    for r in (0,1,b//2,b-1):
                        a=q*b+r
                        yield a,b
                        yield -a,-b


def main():
    if not sys.argv[1:]:
        raise SystemExit("check_div.py replay ...")
    for path in sys.argv[1:]:
        batch=[]
        for i,pair in enumerate(cases(),1):
            batch.append(pair)
            if len(batch)==256:
                test(path,batch)
                batch.clear()
        if batch:
            test(path,batch)
        print(path,i,"signed divisions OK")


def test(path,batch):
    data="".join(f"divrem {a} {b}\n" for a,b in batch)
    output=subprocess.check_output([Path(path).resolve()],input=data.encode(),timeout=60).splitlines()
    for (a,b),line in zip(batch,output,strict=True):
        r=a%abs(b)
        if line!=f"{(a-r)//b} {r}".encode():
            raise ValueError((a,b,line))


if __name__=="__main__":
    main()
