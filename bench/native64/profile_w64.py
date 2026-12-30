"""Build the W64 distribution tree from local sources, without requiring Git."""
import hashlib
import platform
import shutil
import sys
from pathlib import Path
from auto import generate, ROOT, SRC


def profile(dst):
    if platform.machine().lower() not in ("amd64", "x86_64"):
        raise RuntimeError("W64 currently supported only on x86-64")
    if not dst.resolve().is_relative_to((ROOT / "build").resolve()):
        raise ValueError("use a dedicated directory below build/")
    # The limb substitutions are source-specific. Never silently compile a
    # changed kernel without reviewing the generators and rerunning parity.
    for row in (SRC / "base.sha256").read_text().splitlines():
        digest, name = row.split()
        content = (ROOT/name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest() != digest:
            raise RuntimeError(f"W64: review changes to {name} and rerun parity")
    generate(ROOT, dst)
    for name in ("abi/provider.cpp","abi/razryad.h","abi/rust/Cargo.toml",
                 "abi/rust/Cargo.lock","abi/rust/src/lib.rs","rust/LICENSE","LICENSE"):
        (dst/name).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,dst/name)


if __name__=="__main__":
    profile(Path(sys.argv[1]))
