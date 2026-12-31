"""Negative package tests, no network or modification of the checkout."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "abi"))
from archive import OS, native
from verify_wheel import verify_wheel
from versioning import sync


class Packages(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for f in ("VERSION", "LICENSE", "abi/versioning.py", "bindings/python/wheel_build.py",
                  "bindings/python/razryad/__init__.py", "bindings/csharp/Razryad.csproj",
                  "embedded/arduino/library.properties"):
            self.copy(f)
        for folder in ("rust", "abi/rust", "embedded", "embedded/avr"):
            for name in ("Cargo.toml", "Cargo.lock"):
                self.copy(folder + "/" + name)

    def copy(self, f):
        (self.root/f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/f, self.root/f)

    def test_version(self):
        sync(self.root)
        (self.root/"VERSION").write_text("55.66.77\n")
        with self.assertRaises(ValueError):
            sync(self.root)
        sync(self.root, write=True)
        self.assertEqual(sync(self.root), "55.66.77")
        (self.root/"VERSION").write_text("../bad")
        with self.assertRaises(ValueError):
            sync(self.root, write=True)

    def test_wheel(self):
        v = sync(self.root)
        out = self.root/"build"/OS
        out.mkdir(parents=True)
        lib = out/native("razryad_cpp")
        lib.write_bytes(b"fixture")
        subprocess.run([sys.executable, "-B", "bindings/python/wheel_build.py"],
                       cwd=self.root, check=True)
        wheel, = out.glob("*.whl")
        verify_wheel(wheel, v, lib)
        with ZipFile(wheel) as z:
            files = {f:z.read(f) for f in z.namelist()}
        record = f"razryad-{v}.dist-info/RECORD"
        for key, value in [(record, files[record].rsplit(b"\n", 2)[0] + b"\n"),
                           ("razryad/__init__.py", b"changed"), ("unexpected", b"extra")]:
            with ZipFile(wheel, "w") as z:
                for name, blob in {**files, key:value}.items():
                    z.writestr(name, blob)
            with self.assertRaises(ValueError):
                verify_wheel(wheel, v, lib)


if __name__ == "__main__":
    unittest.main()
