"""Compare binary GCD to a checked Lehmer batch implementation."""
from paired import compare, compile_cpp, ROOT, SRC, EXT, groups
from accelerated import accelerated


def inject(p):
    s=p.read_text(encoding="utf-8")
    key="    BigInt gcd(const BigInt& other) const"
    if s.count(key)!=1:
        raise ValueError("unexpected gcd signature")
    s=s.replace(key,(SRC/"lehmer.hpp").read_text()+key.replace(" gcd("," gcd_binary("))
    p.write_text(s,encoding="utf-8")


def enable(dst):
    inject(dst/"cpp/razryad.hpp")
    p=dst/"rust/src/lib.rs"
    s=p.read_text(encoding="utf-8")
    key="    pub fn gcd(&self, other: &Self) -> Self {"
    if s.count(key)!=1:
        raise ValueError("unexpected Rust gcd signature")
    s=s.replace(key,(SRC/"lehmer.rs").read_text()+key.replace(" gcd("," gcd_binary("))
    p.write_text(s,encoding="utf-8")


def build(dst):
    accelerated(dst)
    enable(dst)
    compile_cpp(dst,"replay",dst/"cpp/replay.cpp")


if __name__=="__main__":
    dst=ROOT/"build/r143"/("lehmer-win" if EXT else "lehmer-linux")
    build(dst)
    engines={"binary":compile_cpp(dst,"binary",flags=["-DRZ_BINARY_GCD"]),
             "lehmer":compile_cpp(dst,"lehmer")}
    data={k:v for k,v in groups() if k[0] in ("gcd","lcm")}
    compare(engines,data,dst/"gcd.csv")
