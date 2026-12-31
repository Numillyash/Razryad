"""Run after bz_reuse.py, or use --arena after arena.py. Single-threaded allocation counters, not timing."""
import csv
import statistics
import subprocess as sp
import sys
from bz_reuse import EXT, cases, OUT as REUSE_OUT
from paired import SRC, compile_cpp


def measure(stage, rows, writer, out, arena=False):
    dst = out / stage
    # MinGW DLLs can use a different delete for a block with our header.
    cpp = compile_cpp(dst, "meter", SRC / "bz_alloc.cpp", flags=["-static"] if EXT else [])
    rust = dst / ("meter_rs" + EXT)
    sp.run(["rustc", "-O", "--edition=2021", SRC / "bz_alloc.rs", "--extern",
            f"razryad={dst}/target/release/librazryad.rlib", "-o", rust], check=True)
    data = "".join(x.rsplit(" ", 2)[0] + "\n" for _, _, _, x, _ in rows)
    for lang, exe in (("cpp", cpp), ("rust", rust)):
        lines = sp.check_output([exe], input=data.encode(), timeout=120).decode().splitlines()
        if len(lines) != len(rows):
            raise ValueError((exe, len(lines)))
        groups = {}
        for (bits, kind, i, _, expected), line in zip(rows, lines):
            calls, total, peak, result = line.split(" ", 3)
            metrics = tuple(map(int, (calls, total, peak)))
            if result != expected or not (0 < metrics[2] <= metrics[1] and metrics[0] > 0):
                raise ValueError((lang, bits, kind, i))
            if arena and stage == "new" and kind == "dense" and bits >= 16384:
                # Two outputs (n+1, n) and one scratch (2n), for positive inputs.
                size = (4 * (bits // 64) + 1) * 8
                if metrics != (3, size, size):
                    raise ValueError(("arena budget", lang, bits, i, metrics))
            writer.writerow([stage, lang, bits, kind, i, *metrics])
            if kind == "dense":
                groups.setdefault(bits, []).append(metrics)
        for bits, values in groups.items():
            print(stage, lang, bits, *map(statistics.median, zip(*values)))


if __name__ == "__main__":
    if sys.argv[1:] == ["--arena"]:
        from arena import OUT
    else:
        OUT = REUSE_OUT
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(50000)
    rows = [(bits, kind, i, x, y) for (_, bits, kind), group in cases()
            for i, (x, y) in enumerate(group)]
    with (OUT / "alloc.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow("stage lang bits kind input calls total peak".split())
        for stage in ("old", "new"):
            measure(stage, rows, writer, OUT, arena=OUT != REUSE_OUT)
