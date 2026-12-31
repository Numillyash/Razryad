"""Direct public API boundary tests. Use --fast after abi/build.py --fast."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess as sp
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OS = "windows" if os.name == "nt" else "linux"
EXT = ".exe" if os.name == "nt" else ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fast", action="store_true")
    args = parser.parse_args()
    src = ROOT / "build" / OS / "fast/source" if args.fast else ROOT
    if not (src / "cpp/razryad.hpp").is_file():
        parser.error("generate the fast source first with python abi/build.py --fast")
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        cpp, rust = out / ("cpp_test" + EXT), out / ("rust_test" + EXT)
        cxx = shlex.split(os.environ.get("CXX", "g++"), posix=os.name != "nt")
        sp.run([*cxx, "-O3", "-DNDEBUG", "-std=c++17", "-I", src / "cpp",
                HERE / "bounds.cpp", "-o", cpp], check=True)
        sp.run([cpp], check=True, timeout=60)
        sp.run(["cargo", "build", "--release", "--lib", "--offline", "--locked",
                "--manifest-path", src / "rust/Cargo.toml", "--target-dir", out], check=True)
        sp.run(["rustc", "-O", "--edition=2021", "--extern",
                f"razryad={out / 'release/librazryad.rlib'}",
                HERE / "bounds.rs", "-o", rust], check=True)
        sp.run([rust], check=True, timeout=60)


if __name__ == "__main__":
    main()
