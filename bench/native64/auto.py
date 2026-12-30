"""Create independent W64 school/auto build trees, never edit the W32 core."""
import subprocess as sp
from build import ROOT, SRC, BASE, EXT
from borrow import explicit_borrow
import generate_cpp
import generate_rust

OUT = ROOT / "build/r141"


def materialize():
    original = OUT/"w32"
    for name in ("cpp/razryad.hpp","cpp/replay.cpp","cpp/karatsuba.hpp","bench/native.cpp",
                 "rust/Cargo.toml","rust/Cargo.lock","rust/src/lib.rs","rust/src/words.rs",
                 "rust/src/karatsuba.rs","rust/examples/replay.rs","rust/examples/timing.rs"):
        dest = original/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(sp.check_output(["git","show",f"{BASE}:{name}"],cwd=ROOT))
    for variant in ("school","auto"):
        dst = OUT/variant
        generate_cpp.generate(original,dst)
        generate_rust.generate(original,dst)
        cpp = dst/"cpp/razryad.hpp"
        header = explicit_borrow(cpp.read_text(encoding="utf-8"))
        timer = (original/"bench/native.cpp").read_text(encoding="utf-8")
        (dst/"bench").mkdir(exist_ok=True)
        (dst/"bench/native.cpp").write_text(timer.replace("vector<std::uint32_t>",
                                                         "vector<std::uint64_t>"),encoding="utf-8")
        if variant=="auto":
            # Share the tested kernels, not the old W32-to-W64 packing wrappers.
            kernel = (original/"cpp/karatsuba.hpp").read_text(encoding="utf-8")
            kernel = kernel[kernel.index("namespace razryad::desktop"):kernel.index("// Exact opt-in")]
            header = header.replace("namespace razryad {",kernel+"}\nnamespace razryad {",1)
            key = "    BigUint mul(const BigUint& other) const"
            assert header.count(key)==1
            header = header.replace(key,(SRC/"dispatch.hpp").read_text()+key.replace("mul(","mul_school("))
            rust = dst/"rust/src/lib.rs"
            source = rust.read_text(encoding="utf-8")
            kernel = (original/"rust/src/karatsuba.rs").read_text(encoding="utf-8")
            (dst/"rust/src/karatsuba.rs").write_text(kernel.split("kernel!(w32")[0]+
                                                    "kernel!(w64, u64, u128);\n",encoding="utf-8")
            key = "    pub fn mul(&self, other: &Self) -> Self {"
            assert source.count(key)==2
            source = source.replace("mod words;","mod words;\nmod karatsuba;")
            source = source.replace(key,(SRC/"dispatch.rs").read_text()+key.replace("mul(","mul_school("),1)
            rust.write_text(source,encoding="utf-8")
        cpp.write_text(header,encoding="utf-8")


def build():
    materialize()
    for name in ("w32","school","auto"):
        dst = OUT/name
        for program,source in (("timer","bench/native.cpp"),("replay","cpp/replay.cpp")):
            sp.run(["g++","-std=c++17","-O3","-DNDEBUG",dst/source,"-o",dst/(program+EXT)],check=True)
        sp.run(["cargo","build","--offline","--locked","--release","--examples",
                "--manifest-path",dst/"rust/Cargo.toml","--target-dir",dst/"target"],check=True)


if __name__=="__main__":
    build()
