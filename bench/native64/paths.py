"""Verify the actual C++ and Rust dispatch decisions, not only product values."""
import subprocess as sp
from auto import OUT, EXT


def main():
    src=OUT/"auto"
    sp.run(["cargo","build","--offline","--locked","--lib","--release",
            "--manifest-path",src/"rust/Cargo.toml","--target-dir",src/"check"],check=True)
    cases=[(0,0,0),(1,512,0),(24,24,0),(47,47,0),(48,48,48),(49,49,0),
           (52,52,52),(63,63,0),(64,64,64),(64,60,64),(64,59,0),
           (65,64,68),(95,95,96),(96,95,96),(97,97,104),(128,64,0),
           (255,254,256),(512,480,512),(512,479,0),(513,513,0)]
    cpp=['#include "cpp/razryad.hpp"', '#include <cassert>', 'int main(){']
    rust=['use razryad::BigUint;', 'fn main(){']
    for a,b,n in cases:
        for x,y in [(a,b),(b,a)]:
            cpp.append(f'assert(razryad::BigUint::karatsuba_size({x},{y})=={n});')
            rust.append(f'assert_eq!(BigUint::karatsuba_size({x},{y}).unwrap_or(0),{n});')
    (src/"paths.cpp").write_text("\n".join(cpp+["}"]))
    (src/"paths.rs").write_text("\n".join(rust+["}"]))
    for cmd in (["g++","-std=c++17",src/"paths.cpp"],
                ["rustc","--edition=2021",src/"paths.rs","--extern",
                 f"razryad={src}/check/release/librazryad.rlib"]):
        binary=src/(cmd[0]+"-paths"+EXT)
        sp.run([*cmd,"-o",binary],check=True)
        sp.run([binary],check=True)
    print("dispatch OK:",len(cases)*2,"cases per language")


if __name__=="__main__":
    main()
