"""Windows W32: run after python abi/build.py --java --dotnet."""
import csv
import os
from pathlib import Path
import statistics
import subprocess as sp

src = Path(__file__).resolve().parent
root = src.parents[1]
os.chdir(root)
out = root / "build/bindings"
out.mkdir(exist_ok=True, parents=True)
libs = root / "build/windows"
jdk = Path(os.environ["JAVA_HOME"]) / "bin"
jar = libs / "razryad.jar"


def run(*args):
    sp.run(args, check=True)


run("g++", "-std=c++17", "-O3", "-Icpp", src/"Direct.cpp", "-o", out/"cpp.exe")
run("cargo", "build", "--release", "--lib", "--offline", "--locked",
    "--manifest-path", "rust/Cargo.toml", "--target-dir", out/"cargo")
run("rustc", "-O", "--edition=2021", src/"direct.rs", "--extern",
    f"razryad={out}/cargo/release/librazryad.rlib", "-o", out/"rust.exe")
run(jdk/"javac", "-cp", jar, "-d", out, src/"Chain.java")
run("dotnet", "build", src/"Chain.csproj", "-c", "Release", "-p:NuGetAudit=false")

with (out/"times.csv").open("w", newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow("provider bits interface mode sample count ns".split())
    for backend in ("cpp", "rust"):
        env = dict(os.environ, RAZRYAD_LIBRARY=str(libs/f"razryad_{backend}.dll"))
        commands = {
            "direct": [out/(backend+".exe")],
            "java": [jdk/"java", "-Drazryad.bridge="+str(libs/f"jni_{backend}.dll"),
                     "-cp", os.pathsep.join(map(str, (jar,out))), "Chain"],
            "dotnet": ["dotnet", src/"bin/Release/net9.0/Chain.dll"],
        }
        for bits in (256, 4096):
            value = (1 << bits) - 19
            for lang, command in commands.items():
                for mode in (("native",) if lang=="direct" else ("native","decimal")):
                    count = 50000 if lang=="direct" else 4000
                    lines = sp.check_output([*command,str(value),str(count),mode],
                                            env=env, text=True, timeout=120).splitlines()
                    if len(lines)!=12:
                        raise ValueError(lines[:1])
                    samples = []
                    for i,line in enumerate(lines):
                        ns, result = map(int,line.split())
                        if result != (count+1)*value or ns<=0:
                            raise ValueError((lang,mode,i))
                        if i>=5:
                            writer.writerow([backend,bits,lang,mode,i,count,ns])
                            samples.append(ns/count)
                    print(backend,bits,lang,mode,round(statistics.median(samples),1),flush=True)
