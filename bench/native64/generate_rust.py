"""Materialize the pinned W32 algorithms with 64-bit limbs for research only."""
import re
from pathlib import Path


def generate(root: Path, out: Path):
    def save(name, value):
        path = out / "rust" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8", newline="\n")

    def read(name):
        return (root / "rust" / name).read_text(encoding="utf-8")

    def widen(text):
        text = re.sub(r"\b32\b", "64", text).replace("u64", "u128").replace("u32", "u64")
        return text.replace("0xffff_ffff", "0xffff_ffff_ffff_ffff").replace(
            "0x8000_0000", "0x8000_0000_0000_0000")

    save("Cargo.toml",read("Cargo.toml"))
    save("Cargo.lock",read("Cargo.lock"))
    words = widen(read("src/words.rs")).replace("s: u64", "s: u32")
    save("src/words.rs",words)
    # Index/exponent API, the Fibonacci scan, and the decimal radix stay unchanged.
    s = widen(read("src/lib.rs")).replace("pub mod karatsuba;", "")
    s = re.sub(r"\b(n|lo|hi|degree|k|e|FACTORIAL_MAX): u64\b",r"\1: u32",s)
    s = s.replace("0..64 - n.leading_zeros()", "0..32 - n.leading_zeros()")
    s = s.replace("vec![n - k + i]", "vec![u64::from(n - k + i)]").replace(
        "vec![i]", "vec![u64::from(i)]")
    s = s.replace("saturating_sub(2) * 16","saturating_sub(2) * 32")
    s = s.replace("65 - top.leading_zeros()", "129 - top.leading_zeros()")
    s = re.sub(r"\b31\b","63",s)
    # Keep the native GCD tail at the original 64-bit cutoff.
    s = s.replace("a.len() > 2 || b.len() > 2", "a.len() > 1 || b.len() > 1")
    a = s.index("        if a.len() <= 2 {")
    b = s.index("        Self::buf_shl(&mut a", a)
    s = s[:a]+"        if a.len()==1 { a[0]=Self::gcd_u64(a[0],b[0]); }\n"+s[b:]
    a = s.index("    fn buf_to_u128(")
    b = s.index("    fn gcd_u128(", a)
    s = s[:a]+s[b:].replace("gcd_u128(mut a: u128, mut b: u128) -> u128",
                            "gcd_u64(mut a: u64, mut b: u64) -> u64")
    save("src/lib.rs",s)
    save("examples/replay.rs",read("examples/replay.rs"))
    save("examples/timing.rs",read("examples/timing.rs").replace(
        "[w] => *w,", '[w] => u32::try_from(*w).expect("small operand"),'))
