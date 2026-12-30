"""Inject optional x86-64 leaves into the isolated W64 build only."""
import shutil
from profile_w64 import profile, SRC


def accelerated(dst):
    profile(dst)
    p = dst/"cpp/razryad.hpp"
    shutil.copyfile(SRC/"adx.hpp",p.parent/"adx.hpp")
    s=p.read_text(encoding="utf-8")
    def insert(marker,code):
        nonlocal s
        if s.count(marker)!=1:
            raise RuntimeError("W64 source mismatch: "+marker)
        s=s.replace(marker,code+marker)
    insert("namespace razryad::desktop {", '#include "adx.hpp"\n')
    insert("    for (size_t i = 0; i < m; ++i) {\n        D carry", """    if constexpr (sizeof(W)==8) {
        if (x64::try_product(a,m,b,m,out)) return;
    }
""")
    insert("        for (size_t i = 0; i < outer.size(); ++i)", """        if (x64::try_product(outer.data(),outer.size(),inner.data(),inner.size(),out.data()))
            return from_words(std::move(out));
""")
    p.write_text(s,encoding="utf-8")


if __name__ == "__main__":
    from pathlib import Path
    import sys
    accelerated(Path(sys.argv[1]))
