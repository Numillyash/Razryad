"""Create an Arduino IDE ZIP; optionally compile its unpacked example."""
from pathlib import Path
import argparse
import sys
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

here = Path(__file__).resolve().parent
root = here.parents[1]
sys.path.insert(0, str(root / "abi"))
from versioning import sync
v = sync()
parser = argparse.ArgumentParser()
parser.add_argument("--cli", help="arduino-cli executable with arduino:avr installed")
args = parser.parse_args()
archive = root/f"build/RazryadFixed-{v}.zip"
archive.parent.mkdir(exist_ok=True)
with ZipFile(archive, "w", ZIP_DEFLATED) as z:
    for source, name in [(here/"library.properties","library.properties"),
                         (root/"LICENSE","LICENSE"),
                         (here.parent/"fixed.hpp","src/RazryadFixed.h"),
                         (here.parent/"words.hpp","src/words.hpp"),
                         (here.parent/"mac.hpp","src/mac.hpp"),
                         (here/"FixedDemo/FixedDemo.ino","examples/FixedDemo/FixedDemo.ino")]:
        z.write(source,"RazryadFixed/"+name)
print(archive)
if args.cli:
    with tempfile.TemporaryDirectory() as tmp:
        with ZipFile(archive) as z:
            z.extractall(tmp)
        lib = Path(tmp)/"RazryadFixed"
        subprocess.run([args.cli,"compile","--fqbn","arduino:avr:uno","--library",lib,
                        "--build-path",Path(tmp)/"output",lib/"examples/FixedDemo"],check=True)
