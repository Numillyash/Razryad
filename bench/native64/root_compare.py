"""Paired W64 root measurements. Run against two built profile directories."""
import sys
from pathlib import Path

from paired import compare, groups, EXT
from roots import vectors


def root_groups():
    return {k: v for k, v in vectors().items()
            if k[1] >= 2048 and k[2] not in ("k33", "k127")}


if __name__ == "__main__":
    mode, first, second, folder = sys.argv[1:]
    out = Path(folder)
    out.mkdir(exist_ok=True, parents=True)
    if mode == "gmp":
        drivers = {"cpp": Path(first).resolve(), "gmp": Path(second).resolve()}
        compare(drivers, {k: v for k, v in groups() if k[0] == "sqrtrem"}, out / "gmp.csv")
        compare(drivers, root_groups(), out / "nth-gmp.csv")
    elif mode == "paired":
        for lang, name in (("cpp", "cpp_timer"), ("rust", "rs_timer")):
            compare({"old": Path(first) / (name + EXT), "new": Path(second) / (name + EXT)},
                    root_groups(), out / (lang + ".csv"))
    else:
        raise SystemExit("use gmp CPP_TIMER GMP_TIMER OUT or paired OLD_DIR NEW_DIR OUT")
