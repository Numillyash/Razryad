"""Windows LLVM build; RP2040js in Node, Espressif QEMU and nightly in WSL."""
import json
import os
from pathlib import Path
import subprocess as sp

ROOT=Path(__file__).resolve().parents[2]
os.chdir(ROOT)
OUT=Path("build/sim")
OUT.mkdir(parents=True,exist_ok=True)
SRC=Path("embedded/sim")
NIGHTLY=os.environ.get("NIGHTLY","")
QEMU=os.environ.get("QEMU_C3","build/sim/esp/qemu/bin/qemu-system-riscv32")
os.environ.setdefault("RP2040JS",str((OUT/"package").resolve()))


def call(*args):
    return sp.check_output(args,timeout=150,text=True).strip()


def build(cpu,lang,n,control=False,width=None,sweep=False,words_probe=None,compile_only=False):
    arm=cpu=="pico"
    target="thumbv6m-none-eabi" if arm else "riscv32imc-unknown-none-elf"
    flags=(["--target=arm-none-eabi","-mcpu=cortex-m0plus","-mthumb"] if arm else
           ["--target=riscv32-none-elf","-march=rv32imc","-mabi=ilp32","-msmall-data-limit=0"])
    flags+=["-Os","-ffreestanding","-fno-builtin","-ffunction-sections","-fdata-sections",f"-DWORDS={n}","-I",OUT]
    if control: flags.append("-DCONTROL")
    if width: flags.append(f"-DWIDTH={width}")
    objects=[]
    def compile(src,cpp=False):
        obj=OUT/(src.name+".o")
        extra=["-std=c++11","-fno-exceptions","-fno-rtti"] if cpp else []
        call("clang++" if cpp else "clang",*flags,*extra,"-c",src,"-o",obj)
        objects.append(obj)
    compile(SRC/"start.S")
    if lang=="rust": flags.append("-DRUST_CORE")
    compile(SRC/"runtime.c")
    if lang=="rust":
        call("wsl","-e","env","NIGHTLY="+NIGHTLY,"bash","embedded/sim/rust.sh",target,str(n))
        objects.append(OUT/"rust"/target/"release/libfixed_probe.a")
    elif words_probe:
        compile(SRC/(words_probe+".cpp"),True)
    else:
        compile(SRC/("sweep.cpp" if sweep else "products.cpp") if width else Path("embedded/avr/exercise.cpp"),True)
    if arm and lang=="cpp": objects.append(call("arm-none-eabi-gcc","-mcpu=cortex-m0plus","-mthumb","-print-libgcc-file-name"))
    base="0x10000000" if arm else "0x40380000"
    # IRAM and DRAM alias the same C3 SRAM. Reserve 128 KiB for code/vectors.
    ram="0x20000000" if arm else "0x3fca0000"
    script=OUT/"layout.ld"
    script.write_text(f"""ENTRY(_start)
SECTIONS {{
 . = {base};
 .text : {{ *(.text.start) *(.text*) *(.rodata*) . = ALIGN(4); init_begin = .; KEEP(*(.init_array*)) init_end = .; }}
 . = {ram};
 .data : {{ *(.data*) *(.sdata*) }}
 .bss (NOLOAD) : {{ zero_start = .; *(.bss*) *(.sbss*) zero_end = .; }}
 /DISCARD/ : {{ *(.ARM.exidx*) *(.comment*) *(.eh_frame*) }}
}}""")
    elf=OUT/(f"{cpu}-{words_probe}-{width}-{int(control)}.elf" if words_probe else cpu+".elf")
    call("ld.lld.exe","--gc-sections","-T",script,*objects,"-o",elf)
    text,data,bss=map(int,call("llvm-size",elf).splitlines()[-1].split()[:3])
    if not arm and text>0x20000: raise ValueError("IRAM reaches DRAM buffers")
    if data: raise RuntimeError("initialized RAM not supported")
    if any(line.split()[-1] in {"malloc","calloc","realloc","free","__rust_alloc"}
           for line in call("llvm-nm",elf).splitlines() if line.split()):
        raise RuntimeError("heap symbol in probe")
    if compile_only:
        print(elf,text,bss,"build only")
        return
    marker = []
    if sweep:
        marker = [next(line.split()[0] for line in call("llvm-nm",elf).splitlines()
                       if line.endswith(" T stamp"))]
    if arm:
        call("llvm-objcopy","-O","binary",elf,OUT/"pico.bin")
        result=json.loads(call("node",SRC/"pico.cjs",OUT/"pico.bin",*marker))
    else:
        result=json.loads(call("wsl","-e","python3","embedded/sim/esp.py",QEMU,elf.as_posix(),*marker))
    if result["status"] != (2 if control else 0): raise ValueError(result)
    if not sweep:
        result.pop("stamps")
        print(cpu,lang,n,width or "-",text,bss,result,flush=True)
    return dict(result, text=text, bss=bss)


if __name__=="__main__":
    for cpu in ("pico","c3"):
        for lang in ("cpp","rust"):
            for n in (8,128): build(cpu,lang,n)
            build(cpu,lang,8,True)
