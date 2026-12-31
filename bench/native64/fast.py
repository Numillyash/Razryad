"""Combined W64 x86-64 opt-in profile, applied only to a new build tree."""
from accelerated import accelerated
from lehmer import enable
from division import insert_division
from rust_division import apply_candidate, divisions
from paired import compare, compile_cpp, ROOT, SRC, EXT


def fast_cpp(dst):
    p=dst/"cpp/razryad.hpp"
    s=p.read_text(encoding="utf-8")
    a=s.index("    if (b.size() < 8)",s.index("inline void divmod_words("))
    b=s.index("    const std::uint64_t top = v[n - 1];",a)
    s=s[:a]+(SRC/"fastdiv.hpp").read_text(encoding="utf-8")+s[b:]
    p.write_text(s,encoding="utf-8")


if __name__=="__main__":
    import sys
    from pathlib import Path
    if len(sys.argv)==3 and sys.argv[1]=="--specialize":
        dst=Path(sys.argv[2]).resolve()
        if not dst.is_relative_to((ROOT/"build").resolve()):
            raise ValueError("expected an isolated W64 build")
        fast_cpp(dst)
        apply_candidate(dst)
        sys.exit(0)
    dst=ROOT/"build/r150"/("win" if EXT else "linux")
    accelerated(dst)
    enable(dst)
    insert_division(dst/"cpp/razryad.hpp")
    base=compile_cpp(dst,"base")
    fast_cpp(dst)
    new=compile_cpp(dst,"new")
    compile_cpp(dst,"replay",dst/"cpp/replay.cpp")
    compare({"base":base,"new":new},divisions(),dst/"div.csv")
