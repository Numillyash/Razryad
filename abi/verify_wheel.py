"""RZ-Q183: verification for wheels produced by wheel_build.py.

verify_wheel(path, version, native) checks a platform wheel:
  - no duplicate names in the ZIP,
  - the exact content set the builder emits (package __init__,
    embedded native binary under razryad/, and the dist-info
    LICENSE/METADATA/WHEEL/RECORD),
  - RECORD sha256 digests (urlsafe base64, unpadded, as written by
    the builder) and byte lengths for every listed file, with the
    RECORD self-row carrying no hash/size,
  - METADATA Name/Version against the expected version,
  - the embedded razryad/<native name> entry byte-matches the
    given native binary.

path and native are pathlib.Path, version is str. Any mismatch
raises ValueError. Python 3.10+, stdlib only, no asserts.
"""
import base64
import hashlib
import zipfile
from pathlib import Path


def _digest(data: bytes) -> str:
    # Same encoding wheel_build.py writes into RECORD.
    return base64.urlsafe_b64encode(
        hashlib.sha256(data).digest()).decode().rstrip("=")


def verify_wheel(path: Path, version: str, native: Path) -> None:
    path = Path(path)
    native = Path(native)
    info = f"razryad-{version}.dist-info"
    lib = f"razryad/{native.name}"
    record = f"{info}/RECORD"
    expected = {
        "razryad/__init__.py",
        lib,
        f"{info}/LICENSE",
        f"{info}/METADATA",
        f"{info}/WHEEL",
        record,
    }

    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            dupes = sorted({n for n in names if names.count(n) > 1})
            raise ValueError(f"duplicate names in {path.name}: {dupes}")
        missing = sorted(expected - set(names))
        extra = sorted(set(names) - expected)
        if missing or extra:
            raise ValueError(
                f"content mismatch: missing={missing} extra={extra}")
        blobs = {name: z.read(name) for name in names}

    # METADATA name/version.
    meta = {}
    for line in blobs[f"{info}/METADATA"].decode("utf-8").splitlines():
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip()
    if meta.get("Name") != "razryad":
        raise ValueError(f"METADATA Name: {meta.get('Name')!r}")
    if meta.get("Version") != version:
        raise ValueError(f"METADATA Version: {meta.get('Version')!r}")

    # Embedded native binary must byte-match the given file.
    want = native.read_bytes()
    got = blobs[lib]
    if got != want:
        raise ValueError(
            f"{lib} does not match {native.name} "
            f"({len(got)} vs {len(want)} bytes)")

    # RECORD digests and lengths.
    rows = [line for line in blobs[record].decode("utf-8").splitlines()
            if line]
    seen = set()
    for row in rows:
        parts = row.split(",")
        if len(parts) != 3:
            raise ValueError(f"malformed RECORD row: {row!r}")
        name, digest, size = parts
        if name in seen:
            raise ValueError(f"duplicate RECORD row: {name}")
        seen.add(name)
        if name == record:
            if digest or size:
                raise ValueError(
                    f"RECORD self-row must carry no hash/size: {row!r}")
            continue
        if name not in blobs:
            raise ValueError(f"RECORD references missing file: {name}")
        data = blobs[name]
        if not digest.startswith("sha256="):
            raise ValueError(f"unsupported digest in RECORD: {digest!r}")
        if digest != f"sha256={_digest(data)}":
            raise ValueError(f"sha256 mismatch for {name}")
        if size != str(len(data)):
            raise ValueError(
                f"length mismatch for {name}: {size} != {len(data)}")
    uncovered = sorted(expected - seen)
    if uncovered:
        raise ValueError(f"RECORD does not cover: {uncovered}")