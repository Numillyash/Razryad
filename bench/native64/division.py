"""Compare alternative Knuth D implementations on the same operands."""
from paired import compare, compile_cpp, ROOT, SRC, EXT, groups
from accelerated import accelerated
from lehmer import enable


def insert_division(p):
    import shutil
    shutil.copyfile(SRC/"submul.hpp",p.parent/"submul.hpp")
    s='#include "submul.hpp"\n'+p.read_text(encoding="utf-8")
    a=s.index("inline void divmod_words(")
    b=s.index("} // namespace words",a)
    original=s[a:b].replace("void divmod_words(", "void divmod_short(", 1)
    body=(SRC/"div.hpp").read_text()
    body=body[:body.index("    if (cmp(a, b)")] + """    if (b.size() < 8) {
        divmod_short(a,b,q,r);
        return;
    }
""" + body[body.index("    if (cmp(a, b)"):]
    p.write_text(s[:a]+original+body+s[b:],encoding="utf-8")


def main():
    dst=ROOT/"build/r146"/("win" if EXT else "linux")
    accelerated(dst)
    enable(dst)
    base=compile_cpp(dst,"baseline")
    insert_division(dst/"cpp/razryad.hpp")
    word=compile_cpp(dst,"word",flags=["-DRZ_NO_SUBMUL"])
    candidate=compile_cpp(dst,"candidate")
    compile_cpp(dst,"replay",dst/"cpp/replay.cpp")
    data={k:v for k,v in groups() if k[0] in ("divrem","sqrtrem","lcm")}
    compare({"base":base,"word":word,"adx":candidate},data,dst/"div.csv")


if __name__=="__main__":
    main()
