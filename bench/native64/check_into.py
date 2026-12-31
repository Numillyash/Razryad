"""Build the W64 arena and verify the caller-owned buffers directly."""
import subprocess as sp
import sys
from arena import OUT, SRC, EXT, prepare
from into_vectors import cases


def drivers(stage):
    dst = OUT / stage
    for ext, marker in (("cpp", "int main()"), ("rs", "fn main()")):
        meter = (SRC / ("bz_alloc." + ext)).read_text(encoding="utf8")
        prefix = meter[:meter.index(marker)].replace("use razryad::BigInt;", "")
        src = dst / ("check_into." + ext)
        src.write_text(prefix + (SRC / src.name).read_text(encoding="utf8"), encoding="utf8")
        exe = dst / ("check_" + ext + EXT)
        if ext == "cpp":
            flags = ["-static"] if EXT else []
            sp.run(["g++", "-std=c++17", "-O2", *flags, "-I", dst / "cpp", src, "-o", exe], check=True)
        else:
            sp.run(["rustc", "--edition=2021", "-O", src, "--extern",
                    f"razryad={dst}/target/release/librazryad.rlib", "-o", exe], check=True)
        yield exe


def words(x, n):
    raw = x.to_bytes(8*n, "little")
    return [int.from_bytes(raw[i:i+8], "little") for i in range(0, 8*n, 8)]


def verify(exe, rows):
    for pos in range(0, len(rows), 32):
        batch = rows[pos:pos+32]
        data = "".join(" ".join(map(str, [n, *words(a, 2*n), *words(b, n)])) + "\n"
                       for n, a, b in batch)
        lines = sp.check_output([exe], input=data.encode(), timeout=120).splitlines()
        if len(lines) != len(batch):
            raise ValueError((exe, pos, len(lines)))
        for i, ((n, a, b), line) in enumerate(zip(batch, lines)):
            q, r = divmod(a, b)
            product = (a % (1 << (64*n))) * b
            expected = words(product, 2*n) + words(q, n+1) + words(r, n)
            if list(map(int, line.split())) != expected:
                raise ValueError((exe, pos+i, n))
    print(exe, len(rows), "pairs OK")


if __name__ == "__main__":
    rows = list(cases())
    if not rows:
        raise ValueError("empty input")
    for stage, leaf in (("into", 128), ("into_stress", 2)):
        if "--built" not in sys.argv:
            prepare(stage, leaf)
        for driver in drivers(stage):
            verify(driver, rows)
