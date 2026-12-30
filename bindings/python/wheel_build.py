"""Build a platform-specific wheel containing the C++ ABI provider."""
import base64
import hashlib
from pathlib import Path
import sys
import sysconfig
import zipfile

root = Path(__file__).resolve().parents[2]
win = sys.platform == "win32"
out = root / "build" / ("windows" if win else "linux")
lib = "razryad_cpp.dll" if win else "librazryad_cpp.so"
tag = "py3-none-" + sysconfig.get_platform().replace("-", "_").replace(".", "_")
info = "razryad-0.1.0.dist-info"
files = {
    "razryad/__init__.py": Path(__file__).with_name("razryad").joinpath("__init__.py").read_bytes(),
    "razryad/" + lib: (out/lib).read_bytes(),
    info+"/LICENSE": (root/"LICENSE").read_bytes(),
    info+"/METADATA": b"Metadata-Version: 2.1\nName: razryad\nVersion: 0.1.0\nLicense: Apache-2.0\nRequires-Python: >=3.10\n",
    info+"/WHEEL": f"Wheel-Version: 1.0\nGenerator: razryad\nRoot-Is-Purelib: false\nTag: {tag}\n".encode(),
}
wheel = out/f"razryad-0.1.0-{tag}.whl"
with zipfile.ZipFile(wheel, "w", compression=zipfile.ZIP_DEFLATED) as z:
    rows = []
    for path, data in files.items():
        z.writestr(path, data)
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        rows.append(f"{path},sha256={digest},{len(data)}\n")
    record = info+"/RECORD"
    z.writestr(record, "".join(rows)+record+",,\n")
print(wheel)
