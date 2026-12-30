"""Isolate the cost of the temporary used by C++ binary GCD subtraction."""
import csv
import random
import subprocess as sp
from build import OUT, EXT, SRC
from run import batch, groups


def explicit_borrow(s):
    i = s.index("    __uint128_t borrow",s.index("inline void BigInt::buf_sub"))
    j = s.index("    words::trim(a);", i)
    s = s[:i]+"""    std::uint64_t borrow = 0;
    for (size_t i = 0; i < a.size(); ++i) {
        const auto x = a[i];
        const auto y = i < b.size() ? b[i] : 0;
        const auto diff = x - y;
        a[i] = diff - borrow;
        borrow = (x < y) | (diff < borrow);
    }
"""+s[j:]
    return s


def main():
    directory = OUT/"borrow"
    directory.mkdir(exist_ok=True)
    s = (OUT/"w64/cpp/razryad.hpp").read_text()
    s = explicit_borrow(s)
    (directory/"razryad.hpp").write_text(s)
    for src,name in [(SRC/"timer.cpp","timer"),(OUT/"w64/cpp/replay.cpp","replay")]:
        (directory/src.name).write_bytes(src.read_bytes())
        sp.run(["g++","-std=c++17","-O3","-DNDEBUG",directory/src.name,
                "-o",directory/(name+EXT)],check=True)
    drivers = {"W32":OUT/"w32"/("cpp_timer"+EXT),"W64":OUT/"w64"/("cpp_timer"+EXT),
               "borrow64":directory/("timer"+EXT)}
    data = {k:v for k,v in groups() if k[0] in ("gcd","lcm")}
    keys = list(data)
    counts = {k: max(1, round(5000/k[1])) for k in keys}
    rng = random.Random(142)
    order = list(drivers)
    with (OUT/"borrow.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow("sample variant op bits ns".split())
        for sample in range(15):
            rng.shuffle(keys)
            for name in order:
                for k,dt in batch(drivers[name],keys,data,counts).items():
                    writer.writerow([sample,name,*k,dt/counts[k]/len(data[k])])
            order.append(order.pop(0))


if __name__=="__main__":
    main()
