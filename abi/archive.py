"""Build, verify and stage W32 candidates locally. Never publish or tag."""
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess as sp
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

from versioning import ROOT, sync
from verify_wheel import verify_wheel

WIN = os.name == "nt"
OS = "windows" if WIN else "linux"
TAG = "win_amd64" if WIN else "linux_x86_64"


def run(cwd, *args, env=None):
    sp.run(args, cwd=cwd, env=env, check=True)


def native(name):
    return name+".dll" if WIN else "lib"+name+".so"


def assemble(src, v, target):
    out = src/"build"/OS
    wheel = out/f"razryad-{v}-py3-none-{TAG}.whl"
    files = [src/f for f in ("VERSION", "abi/razryad.h", "LICENSE", "AUTHORS.md",
                             "docs/bindings.ru.md", "examples/choose.py", "examples/fib.c")]
    files += [out/native(name) for name in ("razryad_cpp", "razryad_rust", "jni_cpp", "jni_rust")]
    files += [out/"razryad.jar", wheel]
    if WIN:
        files.append(out/f"Razryad.{v}.nupkg")
    for f in files:
        if not f.is_file() or not f.stat().st_size:
            raise ValueError(f"Missing release input: {f.name}")
    verify_wheel(wheel, v, out/native("razryad_cpp"))
    with ZipFile(out/"razryad.jar") as jar:
        if f"Implementation-Version: {v}" not in jar.read("META-INF/MANIFEST.MF").decode().splitlines():
            raise ValueError("JAR version mismatch")
    with ZipFile(target, "x", ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.name)
    with ZipFile(target) as z:
        if z.testzip() or z.namelist() != [f.name for f in files]:
            raise ValueError("Invalid archive")
        z.extractall(target.parent/"unpacked")


def consume(src, v):
    unpacked = src/"unpacked"
    env = os.environ.copy()
    for key in ("PYTHONPATH", "RAZRYAD_LIBRARY"):
        env.pop(key, None)
    # A private, disposable installation; never touch the user's site-packages.
    run(src, sys.executable, "-m", "venv", "venv", env=env)
    py = src/"venv"/("Scripts/python.exe" if WIN else "bin/python")
    run(src, py, "-I", "-m", "pip", "--isolated", "install", "--no-index", "--no-deps",
        unpacked/f"razryad-{v}-py3-none-{TAG}.whl", env=env)
    jdk = Path(env["JAVA_HOME"])/"bin" if "JAVA_HOME" in env else Path(shutil.which("javac")).parent
    run(src, jdk/"javac", "-cp", unpacked/"razryad.jar", "-d", src, "bindings/java/Test.java")
    if WIN:
        app = src/"consumer"
        app.mkdir()
        shutil.copyfile(src/"bindings/csharp/test/Program.cs", app/"Program.cs")
        (app/"Test.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net9.0</TargetFramework>'
            '<OutputType>Exe</OutputType></PropertyGroup><ItemGroup>'
            f'<PackageReference Include="Razryad" Version="[{v}]" /></ItemGroup></Project>')
        env["NUGET_PACKAGES"] = str(src/"packages")
        run(app, "dotnet", "restore", "--source", unpacked, "-p:NuGetAudit=false", env=env)
        run(app, "dotnet", "build", "--no-restore", "-c", "Release", env=env)
    for backend in ("cpp", "rust"):
        lib = unpacked/native("razryad_"+backend)
        if backend == "rust":
            env["RAZRYAD_LIBRARY"] = str(lib)
        example = unpacked/("fib.exe" if WIN else "fib")
        link = [lib] if WIN else ["-L", unpacked, "-lrazryad_"+backend, "-Wl,-rpath,$ORIGIN"]
        run(unpacked, "gcc", "-std=c11", "fib.c", *link, "-o", example)
        if sp.check_output([example], cwd=unpacked) != b"354224848179261915075":
            raise ValueError("C package example failed")
        run(src, py, "-I", "-B", "tests/abi.py", env=env)
        run(unpacked, py, "-I", "-B", "choose.py", env=env)
        runtime = dict(env, RAZRYAD_LIBRARY=str(lib))
        run(src, jdk/"java", "-Drazryad.bridge="+str(unpacked/native("jni_"+backend)),
            "-cp", os.pathsep.join(map(str, (unpacked/"razryad.jar", src))), "Test", env=runtime)
        if WIN:
            run(app, "dotnet", "bin/Release/net9.0/Test.dll", env=runtime)


def main():
    if platform.system() not in ("Windows","Linux") or platform.machine().lower() not in ("amd64","x86_64"):
        raise SystemExit("Release profiles require Windows or Linux x86-64")
    v = sync()
    dest = ROOT/"build"/"dist"/v/OS
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        src = Path(tmp)
        for folder in ("abi", "bindings", "cpp", "rust", "embedded", "examples", "tests", "docs"):
            shutil.copytree(ROOT/folder, src/folder, ignore=shutil.ignore_patterns(
                "target", "bin", "obj", "__pycache__", "*.class", "*.dll", "*.so"))
        for name in ("VERSION", "LICENSE", "AUTHORS.md"):
            shutil.copyfile(ROOT/name, src/name)
        run(src, sys.executable, "-B", "tests/abi_ids.py")
        run(src, sys.executable, "-B", "abi/build.py", "--java", *(["--dotnet"] if WIN else []))
        run(src, sys.executable, "-B", "bindings/python/wheel_build.py")
        run(src, sys.executable, "-B", "embedded/arduino/package.py")
        archive = src/f"razryad-{v}-{OS}-x86_64.zip"
        assemble(src, v, archive)
        consume(src, v)
        outputs = [archive, src/"build"/f"RazryadFixed-{v}.zip"]
        with ZipFile(outputs[1]) as z:
            members = ["library.properties", "LICENSE", "src/RazryadFixed.h", "src/words.hpp",
                       "src/mac.hpp", "examples/FixedDemo/FixedDemo.ino"]
            if sorted(z.namelist()) != sorted("RazryadFixed/"+f for f in members) or z.testzip():
                raise ValueError("Invalid Arduino ZIP")
            if "version="+v not in z.read("RazryadFixed/library.properties").decode().splitlines():
                raise ValueError("Arduino version mismatch")
        sums = src/"SHA256SUMS.txt"
        sums.write_text("".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n"
                                for f in outputs), encoding="ascii", newline="\n")
        for f in outputs + [sums]:
            f.replace(dest/f.name)
        print(dest)


if __name__ == "__main__":
    main()
