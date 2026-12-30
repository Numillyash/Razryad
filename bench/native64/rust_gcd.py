"""Paired Rust runs from two generated W64 crates, identical driver."""
import subprocess as sp
from paired import compare, ROOT, SRC, EXT, groups
from profile_w64 import profile
from lehmer import enable


def build(dst,hybrid):
    profile(dst)
    if hybrid:
        enable(dst)
    target=dst/"target"
    sp.run(["cargo","build","--offline","--locked","--release","--lib","--examples",
            "--manifest-path",dst/"rust/Cargo.toml","--target-dir",target],check=True)
    exe=dst/("timer"+EXT)
    sp.run(["rustc","-O","--edition=2021",SRC/"timer.rs","--extern",
            f"razryad={target}/release/librazryad.rlib","-o",exe],check=True)
    return exe


if __name__=="__main__":
    dst=ROOT/"build/r143"/("rust-win" if EXT else "rust-linux")
    drivers={name:build(dst/name,name=="lehmer") for name in ("binary","lehmer")}
    data={k:v for k,v in groups() if k[0] in ("gcd","lcm")}
    compare(drivers,data,dst/"gcd.csv")
