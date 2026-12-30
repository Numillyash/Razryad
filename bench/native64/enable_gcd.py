"""Enable the hybrid only in an already generated W64 directory."""
from pathlib import Path
import sys
from lehmer import ROOT, enable

if __name__ == "__main__":
    directory = Path(sys.argv[1]).resolve()
    if not directory.is_relative_to((ROOT/"build").resolve()):
        raise ValueError("expected W64 build directory")
    enable(directory)
