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
    insert("        for (size_t i = 0; i + 1 < n; ++i) {",
           "        if (!x64::try_triangle(words_.data(), n, out.data()))\n")
    # A previous remainder is strictly less than the single-word divisor.
    i = s.index("        const __uint128_t d = b[0];")
    j = s.index("        trim(q);",i)
    s = s[:i]+"""        std::uint64_t rem = 0;
        for (size_t i = a.size(); i-- > 0;)
            q[i] = x64::divide_word(rem, a[i], b[0], rem);
"""+s[j:]
    marker = "std::min(z / top, B - 1)"
    if s.count(marker)!=1:
        raise RuntimeError("W64 quotient estimate missing")
    s=s.replace(marker,"x64::estimate(u[j+n], u[j+n-1], v[n-1])")
    p.write_text(s,encoding="utf-8")


if __name__ == "__main__":
    from pathlib import Path
    import sys
    accelerated(Path(sys.argv[1]))
