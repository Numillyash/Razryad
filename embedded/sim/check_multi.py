"""Check exact scratch bounds, guard words and products against Python."""
import ctypes as c
from pathlib import Path
import random
import subprocess
import tempfile

src = Path(__file__).resolve().parent
word = c.c_uint16
ptr = c.POINTER(word)


def check(lib):
    lib.probe.argtypes = [ptr, ptr, ptr, c.c_size_t, ptr, c.c_size_t]
    lib.probe.restype = c.c_size_t
    rng = random.Random(138)
    total = 0
    for exp in range(3,11):
        n = 1 << exp
        size = n*2
        mask = (1 << (16*n))-1
        half = (1 << (8*n))-1
        edges = [0,1,half,half+1,mask-half,mask-1,mask]
        for i in range(20000 if n<=128 else 500):
            a,b = ((edges[i//7],edges[i%7]) if i<49 else
                   (rng.getrandbits(n*16),rng.getrandbits(n*16)))
            leaf = 1 << (2 + (i//49+i)%(exp-1))
            length = 2*(n-leaf)
            A = (word*n).from_buffer_copy(a.to_bytes(size,"little"))
            B = (word*n).from_buffer_copy(b.to_bytes(size,"little"))
            out = (word*(2*n+2))()
            scratch = (word*(length+2))()
            for buf in (out,scratch):
                c.memset(buf,0xA5,c.sizeof(buf))
            used = lib.probe(A,B,c.cast(c.byref(out,2),ptr),n,c.cast(c.byref(scratch,2),ptr),leaf)
            if (used!=length or bytes(out)[2:-2]!=(a*b).to_bytes(size*2,"little")
                    or any(v!=0xA5A5 for buf in (out,scratch) for v in (buf[0],buf[-1]))):
                raise ValueError((n,i,leaf))
            total+=1
    print(total,"products OK")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"probe.cpp"
        path.write_text('''#include "multi.hpp"
extern "C" size_t probe(const uint16_t*a,const uint16_t*b,uint16_t*out,
                        size_t n,uint16_t*w,size_t leaf) {
    multi(a,b,out,n,w,leaf);
    return multi_work(n,leaf);
}
''')
        dll=path.with_suffix(".dll")
        subprocess.run(["g++","-std=c++11","-O2","-shared","-fPIC","-I",src,path,"-o",dll],check=True)
        lib=c.CDLL(str(dll))
        check(lib)
        if hasattr(c,"windll"):
            release = c.windll.kernel32.FreeLibrary
            release.argtypes=[c.c_void_p]
            release(lib._handle)
