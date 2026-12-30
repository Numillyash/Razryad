"""Specialize the generated C++ W64 ADX provider only."""
from pathlib import Path
import sys
from division import insert_division, ROOT

if __name__=="__main__":
    src=Path(sys.argv[1]).resolve()
    if not src.is_relative_to((ROOT/"build").resolve()) or not (src/"cpp/adx.hpp").exists():
        raise ValueError("expected an isolated W64 ADX build")
    insert_division(src/"cpp/razryad.hpp")
