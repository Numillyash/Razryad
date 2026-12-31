"""Differential checks for the W8/W16/W32 caller-buffer kernels."""
from pathlib import Path
import os
import subprocess as sp
import sys
from word_vectors import cases, WIDTHS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build/r180"


def row(w, n, a, b, k):
    mask = (1 << (n*w)) - 1

    def words(x, count=n):
        return " ".join(str((x >> (w*i)) & ((1 << w)-1)) for i in range(count))

    request = f"{w} {n} {k} {words(a)} {words(b)}"
    answer = [str((a > b)-(a < b)), words(a+b, n+1)]
    answer.extend(words(x) for x in (abs(a-b), a&b, a|b, a^b, mask^a, (a<<k)&mask, a>>k))
    answer.append(words(a*b, 2*n))
    answer.append(f"{words(a//b)} {words(a%b)}" if b else "zero")
    return request, " ".join(answer)


def verify(drivers):
    for w in WIDTHS:
        rows = [row(w, *args) for args in cases(w)]
        assert len(rows) == 6000
        data = "".join(x+"\n" for x, _ in rows)
        for driver in drivers:
            got = sp.check_output([driver], text=True, input=data, timeout=180)
            for i, ((x, expected), actual) in enumerate(zip(rows, got.splitlines(), strict=True)):
                if actual != expected:
                    raise ValueError((driver, i, x, actual, expected))
            print(driver, w, len(rows), "OK")


if __name__ == "__main__":
    if len(sys.argv)>1:
        verify(sys.argv[1:])
    else:
        OUT.mkdir(exist_ok=True, parents=True)
        name = "words.exe" if os.name == "nt" else "words"
        sp.run(["g++", "-std=c++11", "-O2", "embedded/tests/words.cpp", "-o", OUT/name],
               check=True, cwd=ROOT)
        sp.run(["cargo", "build", "--release", "--offline", "--locked", "--example", "words",
                "--manifest-path", "embedded/Cargo.toml", "--target-dir", OUT], check=True, cwd=ROOT)
        verify([OUT/name, OUT/"release/examples"/name])
