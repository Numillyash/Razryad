"""Build local native providers and exercise C/Python, optionally JNI and .NET."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from versioning import sync

ROOT = Path(__file__).resolve().parents[1]
WIN = os.name == "nt"
OUT = ROOT / "build" / ("windows" if WIN else "linux")
EXT = ".dll" if WIN else ".so"
PREFIX = "" if WIN else "lib"
CXX = ["g++", "-O3", "-std=c++17", "-shared", "-fvisibility=hidden"]
CXX += ["-static", "-static-libgcc", "-static-libstdc++"] if WIN else ["-fPIC"]


def run(*args, **kw):
    subprocess.run(args, cwd=ROOT, check=True, **kw)


def main():
    global OUT
    version = sync()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", action="store_true")
    parser.add_argument("--dotnet", action="store_true")
    parser.add_argument("--w64", action="store_true", help="native x86-64 profile")
    parser.add_argument("--adx", action="store_true", help="enable runtime BMI2/ADX dispatch in W64 C++")
    parser.add_argument("--lehmer", action="store_true", help="enable W64 batched GCD in both providers")
    parser.add_argument("--submul", action="store_true", help="experimental W64 C++ long division (requires --adx)")
    parser.add_argument("--fast", action="store_true", help="combined x86-64 W64 profile with specialized division")
    args = parser.parse_args()
    if args.fast:
        args.w64 = args.adx = args.lehmer = args.submul = True
    if args.submul and not args.adx:
        parser.error("--submul requires --w64 --adx")
    if (args.adx or args.lehmer) and not args.w64:
        parser.error("--adx and --lehmer require --w64")
    source = ROOT
    if args.w64:
        OUT = OUT / ("w64" + ("-adx" if args.adx else "") + ("-lehmer" if args.lehmer else ""))
        if args.submul:
            OUT = OUT.with_name(OUT.name + "-submul")
        if args.fast:
            OUT = OUT.with_name("fast")
        source = OUT / "source"
        generator = "accelerated.py" if args.adx else "profile_w64.py"
        run(sys.executable, "-B", ROOT / "bench/native64" / generator, source)
        if args.lehmer:
            run(sys.executable, "-B", ROOT / "bench/native64/enable_gcd.py", source)
        if args.submul:
            run(sys.executable, "-B", ROOT / "bench/native64/enable_division.py", source)
        if args.fast:
            run(sys.executable, "-B", ROOT / "bench/native64/fast.py", "--specialize", source)
            run(sys.executable, "-B", ROOT / "bench/native64/roots.py", source)
            run(sys.executable, "-B", ROOT / "bench/native64/combinations.py", source)
            run(sys.executable, "-B", ROOT / "bench/native64/decimal_profile.py", source)
            run(sys.executable, "-B", ROOT / "bench/native64/fibonacci.py", source)
            run(sys.executable, "-B", ROOT / "bench/native64/factorial.py", source)
            run(sys.executable, "-B", ROOT / "bench/native64/sums.py", source)
            run(sys.executable, "-B", ROOT / "bench/native64/bitwise.py", source)
            run(sys.executable, "-B", ROOT / "bench/native64/shifts.py", source)
            run(sys.executable, "-B", ROOT / "bench/native64/small.py", source)
            run(sys.executable, "-B", ROOT / "bench/native64/sqrt_profile.py", source)
            run(sys.executable, "-B", ROOT / "bench/native64/div_profile.py", source)
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "cargo"
    run(*CXX, source/"abi/provider.cpp", "-o", OUT / (PREFIX+"razryad_cpp"+EXT))
    flags = os.environ.get("CARGO_ENCODED_RUSTFLAGS")
    if flags is None:
        flags = "\x1f".join(os.environ.get("RUSTFLAGS", "").split())
    flags = (flags + "\x1f" if flags else "") + f"--remap-path-prefix={ROOT}=razryad"
    run("cargo", "build", "--release", "--offline", "--locked", "--manifest-path",
        source/"abi/rust/Cargo.toml", "--target-dir", target,
        env=dict(os.environ, CARGO_ENCODED_RUSTFLAGS=flags))
    rust = PREFIX+"razryad_rust"+EXT
    shutil.copyfile(target/"release"/rust, OUT/rust)
    if args.java:
        jdk = Path(os.environ["JAVA_HOME"]) if "JAVA_HOME" in os.environ else Path(
            shutil.which("javac")).resolve().parents[1]
        classes = OUT/"classes"
        classes.mkdir(exist_ok=True)
        run(jdk/"bin/javac", "-d", classes, "bindings/java/Razryad.java",
            "bindings/java/BigInt.java", "bindings/java/Test.java")
        manifest = OUT/"manifest.mf"
        manifest.write_text(f"Implementation-Version: {version}\n", encoding="ascii")
        run(jdk/"bin/jar", "cfm", OUT/"razryad.jar", manifest, "-C", classes, "org")
    if args.dotnet:
        run("dotnet", "build", "bindings/csharp/test", "-c", "Release", "-p:NuGetAudit=false")
        run("dotnet", "pack", "bindings/csharp", "--no-build", "-c", "Release", "-o", OUT)
    for backend in ("cpp", "rust"):
        name = "razryad_" + backend
        lib = OUT/(PREFIX+name+EXT)
        env = dict(os.environ, RAZRYAD_LIBRARY=str(lib), PYTHONPATH=str(ROOT/"bindings/python"))
        link = [lib] if WIN else ["-L", OUT, "-l"+name, "-Wl,-rpath,$ORIGIN"]
        smoke = OUT/("smoke_"+backend+(".exe" if WIN else ""))
        run("gcc", "-std=c11", "abi/smoke.c", *link, "-o", smoke)
        run(smoke)
        run(sys.executable, "-B", "tests/abi.py", env=env)
        if args.java:
            bridge = OUT/(PREFIX+"jni_"+backend+EXT)
            run(*CXX, "-I", jdk/"include", "-I", jdk/"include"/("win32" if WIN else "linux"),
                "bindings/java/bridge.cpp", *link, "-o", bridge)
            run(jdk/"bin/java", "-Drazryad.bridge="+str(bridge), "-cp",
                os.pathsep.join(map(str, (OUT/"razryad.jar", classes))), "Test", env=env)
        if args.dotnet:
            run("dotnet", "bindings/csharp/test/bin/Release/net9.0/Test.dll", env=env)


if __name__ == "__main__":
    main()
