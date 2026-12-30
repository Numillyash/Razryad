"""One and three repetitions; identical deterministic inputs across widths."""
import csv
import random
from run import build,OUT


def generate(bits, mode, reps):
    w = 16 if mode == 17 else mode
    rng = random.Random(137 + bits)
    mask = (1 << bits) - 1
    pairs = [(mask,mask), (mask,mask-1), (0,mask), (1,1<<(bits-1))]
    pairs.extend((rng.getrandbits(bits),rng.getrandbits(bits)) for _ in range(12))
    with (OUT/"vectors.h").open("w") as f:
        print(f"#define REPS {reps}\nconstexpr size_t N = {bits//w};",file=f)
        print("static const W inputs[][4*N] = {",file=f)
        for a,b in pairs:
            packed = a | (b << bits) | ((a*b) << (2*bits))
            words = [(packed >> i) & ((1<<w)-1) for i in range(0,4*bits,w)]
            print("{"+",".join(map(str,words))+"},",file=f)
        print("};",file=f)
    return len(pairs)


if __name__=="__main__":
    with (OUT/"products.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow("bits mode pico1 pico3 instructions_per_product c3_status".split())
        for bits in (128,256,512,1024,2048):
            for mode in (8,16,32,17):
                values=[]
                for reps in (1,3):
                    count=generate(bits,mode,reps)
                    image=build("pico","cpp",bits,width=mode)
                    layout=(image["text"], image["bss"], image["stack"])
                    if reps==3 and layout!=first: raise ValueError("image layout changed")
                    first=layout
                    values.append(image["instructions"])
                c3=build("c3","cpp",bits,width=mode)
                if values[1]<=values[0]: raise ValueError(values)
                writer.writerow([bits,"K16" if mode==17 else mode,*values,
                                 (values[1]-values[0])/(2*count),c3["status"]])
                f.flush()
