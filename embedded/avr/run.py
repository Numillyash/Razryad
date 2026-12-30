"""Windows driver: AVR-GCC + simulator; optional WSL nightly with rust-src."""
import argparse
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
TOOLS = Path(os.environ["LOCALAPPDATA"]) / "Arduino15/packages/arduino/tools/avr-gcc"
OUT = ROOT / "build/avr"
SRC = ROOT / "embedded/avr"


def tool(name):
    version = "4.8.1*" if name in ("avr-run", "avr-gdb") else "7.3.0*"
    return os.environ.get(name.upper().replace("-", "_").replace("++", "XX")) or next(
        TOOLS.glob(f"{version}/bin/{name}.exe"))


def run(*args, expected=0):
    p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, errors="replace", timeout=180)
    if p.returncode != expected:
        raise RuntimeError(f"{args[0]}: {p.returncode} {p.stdout[-800:]} {p.stderr[-1200:]}")
    return p.stdout + p.stderr


def build(lang, n, paint, nightly, control=False):
    suffix = "-control" if control else ""
    elf = OUT / f"{lang}-{16*n}-{paint}{suffix}.elf"
    flags = ["-mmcu=atmega328p", "-Os", f"-DWORDS={n}", f"-DPAINT={paint}",
             "-ffunction-sections", "-fdata-sections"]
    if lang == "rust":
        run("wsl", "-d", "Ubuntu", "--", "env", f"NIGHTLY={nightly}",
            "bash", "embedded/avr/build.sh", str(n), str(paint), elf.relative_to(ROOT).as_posix(),
            str(int(control)))
    else:
        if control:
            flags.append("-DNEGATIVE_CONTROL")
        run(tool("avr-gcc"), *flags, "-std=gnu11", "-c", SRC/"probe.c", "-o", OUT/"probe.o")
        run(tool("avr-g++"), *flags, "-std=c++11", "-fno-exceptions", "-fno-rtti",
            "-Wl,--gc-sections", SRC/"exercise.cpp", OUT/"probe.o", "-o", elf)
    return elf


def audit(elf, status=0):
    text, data, bss = map(int, run(tool("avr-size"),elf).splitlines()[-1].split()[:3])
    static = data+bss
    if text+data>32768 or static>=2048:
        raise ValueError("device capacity exceeded")
    if re.search(r" (malloc|free|calloc|realloc|_Zn[aw]\w*|\S*__rust_alloc\w*)$",
                 run(tool("avr-nm"),elf), re.M):
        raise ValueError("heap symbol")
    result = run(tool("avr-run"), "-v", elf, expected=5)
    cycles = int(re.search(r"cycles\s+(\d+)",result)[1])
    dbg = run(tool("avr-gdb"), "-nx", "-batch", elf, "-ex", "target sim", "-ex", "load",
              "-ex", "run", "-ex", "info registers r24 r25 r22 sp")
    def reg(name):
        return int(re.search("^"+name+r"\s+0x([0-9a-f]+)",dbg,re.M)[1],16)
    left = reg("r24") + 256*reg("r25")
    if ("SIGTRAP" not in dbg or reg("sp")!=0x8008fd or reg("r22")!=status
            or not 32 <= left < 2048-static):
        raise RuntimeError(dbg[-600:])
    return text+data,static,2048-static-left,left,cycles


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nightly", help="absolute WSL Rust nightly prefix")
    parser.add_argument("--rust-only",action="store_true")
    args=parser.parse_args()
    if args.rust_only and not args.nightly:
        parser.error("--rust-only requires --nightly")
    OUT.mkdir(parents=True,exist_ok=True)
    print("language bits flash static stack_est untouched cycles")
    for lang in (["rust"] if args.rust_only else ["cpp","rust"] if args.nightly else ["cpp"]):
        for n in (8,128):
            rows=[audit(build(lang,n,p,args.nightly)) for p in (165,90)]
            if rows[0][:4]!=rows[1][:4]:
                raise RuntimeError(rows)
            print(lang,n*16,*rows[0],flush=True)
        audit(build(lang,8,165,args.nightly,control=True),status=2)
        print(lang, "negative control: expected status 2")
