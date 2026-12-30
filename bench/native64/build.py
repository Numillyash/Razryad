"""Reproduce the two widths from exactly the same Git snapshot."""
from pathlib import Path
import os
import subprocess as sp
import generate_cpp
import generate_rust

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(__file__).resolve().parent
OUT = ROOT / "build/r140"
BASE = "03e5141bd59d554de6617bdbc5bd7e0fff00c4ae"
EXT = ".exe" if os.name == "nt" else ""


def build():
    base = OUT/"w32"
    for name in ("cpp/razryad.hpp", "cpp/replay.cpp", "rust/Cargo.toml", "rust/Cargo.lock",
                 "rust/src/lib.rs", "rust/src/words.rs", "rust/src/karatsuba.rs",
                 "rust/examples/replay.rs", "rust/examples/timing.rs"):
        dest = base/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(sp.check_output(["git","show",f"{BASE}:{name}"],cwd=ROOT))
    generate_cpp.generate(base,OUT/"w64")
    generate_rust.generate(base,OUT/"w64")
    for width in (32,64):
        src = OUT/f"w{width}"
        target = src/"target"
        sp.run(["cargo","build","--offline","--locked","--release","--example","replay",
                "--manifest-path",src/"rust/Cargo.toml","--target-dir",target],check=True)
        sp.run(["cargo","build","--offline","--locked","--release",
                "--manifest-path",src/"rust/Cargo.toml","--target-dir",target],check=True)
        sp.run(["rustc","-O","--edition=2021",SRC/"timer.rs","--extern",
                f"razryad={target}/release/librazryad.rlib","-o",src/("rs"+EXT)],check=True)
        for file,name in [(SRC/"timer.cpp","cpp_timer"),(src/"cpp/replay.cpp","replay")]:
            sp.run(["g++","-std=c++17","-O3","-DNDEBUG","-I",src/"cpp",file,
                    "-o",src/(name+EXT)],check=True)


if __name__=="__main__":
    build()
