"""Compare exact full products, not a truncated modular multiplication."""
import random
import re
from run import tool, run, OUT, SRC


def vectors(bits):
    rng = random.Random(136+bits)
    m = (1<<bits)-1
    pairs = [(m,m),(m,m-1),(0,m),(1,1<<(bits-1))]
    pairs += [(rng.getrandbits(bits),rng.getrandbits(bits)) for _ in range(12)]
    size = bits//8
    with (OUT/"vectors.h").open("w") as f:
        print(f"#define BYTES {size}",file=f)
        print("static const uint8_t inputs[][4*BYTES] PROGMEM = {",file=f)
        for a,b in pairs:
            row = a.to_bytes(size,"little")+b.to_bytes(size,"little")+(a*b).to_bytes(2*size,"little")
            print("{"+",".join(map(str,row))+"},",file=f)
        print("};",file=f)
    return len(pairs)


def measure(width, asm, reps):
    elf=OUT/"width.elf"
    flags=[] if asm else ["-DRZ_PORTABLE"]
    run(tool("avr-g++"),"-mmcu=atmega328p","-Os","-std=c++11","-fno-exceptions","-fno-rtti",
        f"-DWIDTH={width}",f"-DREPS={reps}",*flags,"-I",OUT,"-I",SRC.parent,
        SRC/"widths.cpp","-o",elf)
    text,data,bss=map(int,run(tool("avr-size"),elf).splitlines()[-1].split()[:3])
    sim=run(tool("avr-run"),"-v",elf,expected=5)
    dbg=run(tool("avr-gdb"),"-nx","-batch",elf,"-ex","target sim","-ex","load",
            "-ex","run","-ex","info registers r22")
    if "SIGTRAP" not in dbg or not re.search(r"^r22\s+0x0+\s",dbg,re.M):
        raise ValueError(dbg[-400:])
    return int(re.search(r"cycles\s+(\d+)",sim)[1]),text+data,bss+data


OUT.mkdir(exist_ok=True,parents=True)
print("bits,width,asm,cycles1,cycles3,cycles_per_product,flash,static")
for bits in (128,256,512,1024,2048):
    count=vectors(bits)
    for width,asm in ((8,False),(16,False),(32,False),(16,True)):
        a,flash,ram=measure(width,asm,1)
        b,f2,r2=measure(width,asm,3)
        if b<=a or (f2,r2)!=(flash,ram):
            raise ValueError("inconsistent image")
        print(bits,width,int(asm),a,b,(b-a)/(2*count),flash,ram,sep=",",flush=True)
