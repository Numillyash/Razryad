"""One source of release numbers. ABI version is independent."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SEMVER = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"


def version(root=ROOT):
    value = (root / "VERSION").read_text(encoding="ascii").strip()
    if not re.fullmatch(SEMVER, value):
        raise ValueError("VERSION must contain MAJOR.MINOR.PATCH")
    return value


def sync(root=ROOT, write=False):
    value = version(root)
    fields = [
        ("embedded/arduino/library.properties", r"^version=("+SEMVER+r")$", 1),
        ("bindings/csharp/Razryad.csproj", r"<Version>("+SEMVER+r")</Version>", 1),
    ]
    for folder, count in (("rust", 1), ("abi/rust", 2), ("embedded", 1), ("embedded/avr", 2)):
        fields.append((folder+"/Cargo.toml", r'^version = "('+SEMVER+r')"$', 1))
        fields.append((folder+"/Cargo.lock",
                       r'^name = "(?:razryad|razryad-rust|razryad-fixed|fixed-probe)"\nversion = "('+SEMVER+r')"$', count))
    changes = {}
    for name, pattern, count in fields:
        path = root / name
        text = path.read_text(encoding="utf8")
        updated, hits = re.subn(pattern, lambda m: m.group().replace(m[1], value), text, flags=re.M)
        if hits != count:
            raise ValueError(f"{name}: expected {count} version fields, found {hits}")
        if text != updated:
            changes[path] = updated
    if changes and not write:
        raise ValueError("Version drift; run python abi/versioning.py --write: " +
                         ", ".join(str(p.relative_to(root)) for p in changes))
    for path, text in changes.items():
        path.write_text(text, encoding="utf8", newline="\n")
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    print(sync(write=parser.parse_args().write))
