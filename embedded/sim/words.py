"""Windows: run the fixed-buffer C++ probe on AVR and RP2040; optional C3."""
import argparse
import importlib.util
import run as sim

spec = importlib.util.spec_from_file_location("avr_probe",sim.ROOT/"embedded/avr/run.py")
avr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(avr)


def uno(width, control, probe):
    out = sim.OUT / f"{probe}-{width}-{int(control)}.elf"
    flags = ["-mmcu=atmega328p", "-Os", "-DWORDS=8", "-DPAINT=165", f"-DWIDTH={width}"]
    if control:
        flags.append("-DCONTROL")
    avr.run(avr.tool("avr-gcc"), *flags, "-c", avr.SRC/"probe.c", "-o",sim.OUT/"words_probe.o")
    avr.run(avr.tool("avr-g++"), *flags, "-std=c++11", "-fno-exceptions", "-fno-rtti",
            sim.SRC/(probe+".cpp"), sim.OUT/"words_probe.o", "-o",out)
    print("avr",width,control,avr.audit(out,2 if control else 0),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("cpu",choices=["avr","pico","c3","c3-build"])
    parser.add_argument("--math",action="store_true")
    args=parser.parse_args()
    cpu=args.cpu
    probe="math_probe" if args.math else "words"
    for width in (8,16,32):
        for control in (False,True):
            if cpu=="avr":
                uno(width,control,probe)
            else:
                sim.build("pico" if cpu=="pico" else "c3","cpp",128//width,control,
                          width,words_probe=probe,compile_only=cpu=="c3-build")
