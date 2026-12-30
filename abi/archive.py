"""Collect the local x86-64 build. Does not publish to any registry."""
import os
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
platform = "windows" if os.name == "nt" else "linux"
out = root / "build" / platform
archive = out / f"razryad-0.1.0-{platform}-x86_64.zip"
files = [root / f for f in ("abi/razryad.h", "LICENSE", "AUTHORS.md", "docs/bindings.ru.md")]
for name in ("razryad_cpp", "razryad_rust"):
    files.append(out / (name+".dll" if os.name == "nt" else "lib"+name+".so"))
for pattern in ("*jni_*.dll", "*jni_*.so", "*.jar", "*.whl", "*.nupkg"):
    files.extend(sorted(out.glob(pattern)))
with ZipFile(archive, "w", ZIP_DEFLATED) as z:
    for path in files:
        z.write(path, path.name)
with ZipFile(archive) as z:
    if z.testzip():
        raise ValueError("archive verification failed")
print(archive)
