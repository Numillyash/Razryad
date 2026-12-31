"""Check ABI v1 operation numbers independently of the current header.

Source-level guard for the current simple enums and Python dispatch.
Fail closed on syntax changes. This complements, not replaces, ABI execution.
"""
import ast
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
OPS = "ADD SUB MUL DIVREM GCD LCM CMP NEG SQUARE SQRTREM POW ROOTREM AND OR XOR NOT SHL SHR FACTORIAL FIB BINOM".split()
METHODS = """
__add__ __sub__ __mul__ divrem gcd lcm __eq__ __neg__ square sqrtrem
__pow__ rootrem __and__ __or__ __xor__ __invert__ __lshift__ __rshift__
factorial fibonacci binomial
""".split()


def read(path):
    return (ROOT / path).read_text(encoding="utf8")


def numbers(path, pattern, prefix="", start=0):
    body = re.search(pattern + r"\s*\{([^}]*)\}", read(path)).group(1)
    result = {}
    value = start
    for item in body.strip().rstrip(",").split(","):
        name, sep, explicit = item.strip().partition("=")
        if sep:
            value = int(explicit)
        key = name.strip().removeprefix(prefix).upper()
        if key in result:
            raise ValueError((path, key))
        result[key] = value
        value += 1
    return result


def python_codes():
    tree = ast.parse(read("bindings/python/razryad/__init__.py"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "BigInt")
    methods = {n.name: n for n in cls.body if isinstance(n, ast.FunctionDef)}
    result = {}
    for op, method in zip(OPS, METHODS, strict=True):
        call, = [c for c in ast.walk(methods[method]) if isinstance(c, ast.Call)
                 and isinstance(c.func, ast.Attribute) and c.func.attr == "_run"]
        result[op] = ast.literal_eval(call.args[0])
    return result


if __name__ == "__main__":
    expected = {name: i for i, name in enumerate(OPS, 1)}
    tables = {
        "C": numbers("abi/razryad.h", "enum rz_op", "RZ_"),
        "Java": numbers("bindings/java/Razryad.java", "enum Op", start=1),
        "C#": numbers("bindings/csharp/Razryad.cs", "enum Op : uint"),
        "Python": python_codes(),
    }
    for language, table in tables.items():
        if table != expected:
            raise ValueError((language, table.items() ^ expected.items()))
        print(language, len(table), "operation IDs OK")
