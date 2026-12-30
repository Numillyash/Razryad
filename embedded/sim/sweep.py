"""Paired instruction counts for schoolbook and recursive Karatsuba."""
import csv
import random
import re
from run import OUT, build, call


def inputs(bits):
    rng = random.Random(138 + bits)
    mask = (1 << bits) - 1
    pairs = [(mask,mask), (mask,mask-1)]
    pairs.extend((rng.getrandbits(bits),rng.getrandbits(bits)) for _ in range(6))
    with (OUT/"cases.h").open("w") as f:
        print(f"constexpr size_t N = {bits//16};",file=f)
        print("static const uint16_t cases[][4*N] = {",file=f)
        for a,b in pairs:
            packed = a | (b << bits) | ((a*b) << (2*bits))
            words = [(packed >> i) & 65535 for i in range(0,4*bits,16)]
            print("{"+",".join(map(str,words))+"},",file=f)
        print("};",file=f)
    return len(pairs)


def main():
    with (OUT/"sweep.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow("cpu bits case leaf_words splits work_bytes instructions".split())
        for bits in (256,512,1024,2048,4096,8192,16384):
            count=inputs(bits)
            n=bits//16
            leaves=[1<<i for i in range(3,n.bit_length())]
            for cpu in ("c3","pico"):
                result=build(cpu,"cpp",bits,width=16,sweep=True)
                asm=call("llvm-objdump","-d",OUT/(cpu+".elf"))
                if not re.search(r"\s+muls?\s+",asm):
                    raise ValueError("missing hardware multiply")
                stamps=result["stamps"]
                if cpu=="c3" and stamps.pop(0)!=101:
                    raise ValueError("rdinstret calibration failed")
                if len(stamps)!=2*count*len(leaves):
                    raise ValueError(len(stamps))
                print(cpu,bits,"text",result["text"],"bss",result["bss"],"stack",result.get("stack"),flush=True)
                for j,(start,end) in enumerate(zip(stamps[::2],stamps[1::2])):
                    leaf=leaves[j%len(leaves)]
                    if end<=start: raise ValueError((start,end))
                    writer.writerow([cpu,bits,j//len(leaves),leaf,(n//leaf).bit_length()-1,
                                     4*(n-leaf),end-start])
                f.flush()


if __name__=="__main__":
    main()
