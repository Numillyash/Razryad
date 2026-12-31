"""Verify decimal normalization and arithmetic across chunk and limb boundaries."""
import math
import random
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"tests"))
from square import check


def cases():
    rng=random.Random(157)
    for n in (1,2,18,19,20,37,38,39,57,76,95,190,999,10000):
        for s in ("9"*n,"0"*n,"1"+"0"*n+"1","1234567890"*n):
            for sign in ("","-"):
                yield "parse "+sign+"000"+s,sign+s if s.strip("0") else "0"
            yield "parse "+s+"X","invalid"
    for n in range(1,514):
        for d in (-1,0,1):
            x=(1<<(64*n))+d
            yield f"add {x} 1",str(x+1)
    for _ in range(100000):
        n=rng.choice((1,18,19,20,37,38,39,76,128,255,512,1024))
        s="".join(rng.choices("0123456789",k=n))
        if rng.randrange(2):
            s="-"+s
        yield "parse "+s,str(int(s))
    yield "factorial 10000",str(math.factorial(10000))


if __name__=="__main__":
    if hasattr(sys,"set_int_max_str_digits"):
        sys.set_int_max_str_digits(150000)
    if not sys.argv[1:]:
        raise SystemExit("check_decimal.py replay ...")
    drivers=[Path(x).resolve() for x in sys.argv[1:]]
    batch=[]
    for i,pair in enumerate(cases(),1):
        batch.append(pair)
        if len(batch)==2000:
            for driver in drivers:
                check(driver,batch)
            batch.clear()
    for driver in drivers:
        if batch:
            check(driver,batch)
        print(driver,i,"answers OK")
