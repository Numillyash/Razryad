#nullable enable
using System;
using System.Linq;
using System.Numerics;
using Razryad;

// RZ-Q153: thorough correctness tests for the Razryad C# adapter.
// .NET 9, no dependencies, no files at runtime. Replaces the tiny smoke
// program (whose original checks are preserved first) and mirrors
// ExtendedTest.java exactly: all 21 ABI operations, signs and Euclidean
// divrem adjustment, invalid/domain/zero-divisor edges, the embedded
// integers.json vectors, upper-edge arguments (10000) once each, and 300
// deterministic random 256-bit pairs compared against
// System.Numerics.BigInteger. The random stream is the same fixed 64-bit
// LCG (seed 153) as in Java, so both languages verify identical vectors.
// Every failed check throws; the run prints "C# OK" only if everything
// passed.
//
// Compile beside Razryad.cs, e.g.:
//   csc ExtendedProgram.cs Razryad.cs -out:ext.exe
// Run with RAZRYAD_LIBRARY pointing at the shared library.

System.Globalization.CultureInfo.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
ulong state = 153;

// Identical LCG in both languages; full 64-bit wrapping steps.
ulong Next() {
    unchecked {
        state = state * 6364136223846793005UL + 1442695040888963407UL;
    }
    return state;
}

void Check(Op op, string a, string? b, params string[] expected) {
    string[] got = Integers.Apply(op, a, b);
    if (!got.SequenceEqual(expected)) {
        throw new Exception($"{op} a={a} b={b ?? "null"}"
            + $" expected {string.Join(" ", expected)} got {string.Join(" ", got)}");
    }
}

void ThrowsAny(Op op, string a, string? b) {
    try {
        Integers.Apply(op, a, b);
    } catch (ArithmeticException) {
        return;
    }
    throw new Exception($"{op} a={a} b={b ?? "null"} expected an exception, got none");
}

void ThrowsDivZero(string a, string b) {
    try {
        Integers.Apply(Op.DivRem, a, b);
    } catch (DivideByZeroException) {
        return;
    }
    throw new Exception("divrem expected DivideByZeroException");
}

// Euclidean (q, r) with 0 <= r < |b|, normalized from .NET's truncating
// division rule.
string[] Euclid(BigInteger a, BigInteger b) {
    BigInteger r = a % b;
    if (r.Sign < 0) r += BigInteger.Abs(b);
    BigInteger q = (a - r) / b;
    return new[] { q.ToString(), r.ToString() };
}

// Floor square root (Newton); avoids relying on BigInteger.Sqrt rounding.
BigInteger ISqrt(BigInteger n) {
    if (n.Sign == 0) {
        return BigInteger.Zero;
    }
    BigInteger x = BigInteger.One << checked((int)((n.GetBitLength()+1)/2));
    while (true) {
        BigInteger y = (x + n / x) >> 1;
        if (y.CompareTo(x) >= 0) {
            return x;
        }
        x = y;
    }
}

BigInteger Fib(int n) {
    BigInteger a = BigInteger.Zero, b = BigInteger.One;
    for (int i = 0; i < n; i++) {
        BigInteger t = a + b;
        a = b;
        b = t;
    }
    return a;
}

BigInteger Binom(int n, int k) {
    if (k > n) {
        return BigInteger.Zero;
    }
    k = Math.Min(k, n - k);
    BigInteger acc = BigInteger.One;
    for (int i = 1; i <= k; i++) {
        acc = acc * (n - k + i) / i;
    }
    return acc;
}

// ---- original smoke checks (preserved) ----
if (!Integers.Apply(Op.DivRem, "-7", "-3").SequenceEqual(new[] { "3", "2" })
    || Integers.Apply(Op.Fib, "100")[0] != "354224848179261915075") {
    throw new Exception("original smoke checks");
}
ThrowsDivZero("1", "0");

// ---- integers.json vectors (embedded; KAT-verified in Python) ----
Check(Op.Square, "-4294967295", null, "18446744065119617025");
Check(Op.Square, "0", null, "0");
Check(Op.Pow, "0", "0", "1");
Check(Op.Pow, "-2", "65", "-36893488147419103232");
ThrowsAny(Op.Pow, "2", "-1");
Check(Op.Gcd, "0", "0", "0");
Check(Op.Gcd, "-84", "30", "6");
Check(Op.Lcm, "-84", "30", "420");
Check(Op.Lcm, "0", "0", "0");
Check(Op.Add, "18446744073709551615", "1", "18446744073709551616");
Check(Op.Sub, "-9223372036854775808", "1", "-9223372036854775809");
Check(Op.Mul, "-4294967296", "4294967296", "-18446744073709551616");
Check(Op.DivRem, "-7", "-3", "3", "2");
Check(Op.DivRem, "-7", "3", "-3", "2");
Check(Op.DivRem, "7", "-3", "-2", "1");
ThrowsDivZero("0", "0");
Check(Op.SqrtRem, "27", null, "5", "2");
Check(Op.SqrtRem, "8", null, "2", "4");
Check(Op.SqrtRem, "18446744073709551616", null, "4294967296", "0");
ThrowsAny(Op.SqrtRem, "-1", null);
Check(Op.Factorial, "0", null, "1");
ThrowsAny(Op.Factorial, "-1", null);
Check(Op.Factorial, "100", null,
    "93326215443944152681699238856266700490715968264381"
    + "62146859296389521759999322991560894146397615651828625"
    + "3697920827223758251185210916864000000000000000000000000");

// ---- signs and Euclidean adjustment ----
Check(Op.Add, "7", "3", "10");
Check(Op.Add, "-7", "-3", "-10");
Check(Op.Add, "-7", "3", "-4");
Check(Op.Add, "7", "-3", "4");
Check(Op.Add, "0", "0", "0");
Check(Op.Sub, "3", "7", "-4");
Check(Op.Sub, "-3", "-7", "4");
Check(Op.Sub, "7", "-3", "10");
Check(Op.Sub, "0", "-5", "5");
Check(Op.Mul, "-7", "3", "-21");
Check(Op.Mul, "7", "-3", "-21");
Check(Op.Mul, "-7", "-3", "21");
Check(Op.Mul, "0", "5", "0");
Check(Op.Square, "-7", null, "49");
Check(Op.DivRem, "7", "3", "2", "1");
Check(Op.DivRem, "7", "1", "7", "0");
Check(Op.DivRem, "-7", "-1", "7", "0");
Check(Op.DivRem, "0", "5", "0", "0");
Check(Op.DivRem, "0", "-5", "0", "0");
Check(Op.Gcd, "12", "18", "6");
Check(Op.Gcd, "-12", "18", "6");
Check(Op.Gcd, "12", "-18", "6");
Check(Op.Gcd, "-12", "-18", "6");
Check(Op.Gcd, "0", "5", "5");
Check(Op.Gcd, "5", "0", "5");
Check(Op.Gcd, "7", "13", "1");
Check(Op.Lcm, "4", "6", "12");
Check(Op.Lcm, "-4", "6", "12");
Check(Op.Lcm, "4", "-6", "12");
Check(Op.Lcm, "-4", "-6", "12");
Check(Op.Lcm, "0", "5", "0");
Check(Op.Lcm, "7", "13", "91");
Check(Op.Cmp, "5", "3", "1");
Check(Op.Cmp, "3", "5", "-1");
Check(Op.Cmp, "4", "4", "0");
Check(Op.Cmp, "-1", "1", "-1");
Check(Op.Cmp, "1", "-1", "1");
Check(Op.Cmp, "0", "0", "0");
Check(Op.Cmp, "-5", "-3", "-1");
Check(Op.Cmp, "0", "-1", "1");
Check(Op.Cmp, "0", "1", "-1");
Check(Op.Neg, "5", null, "-5");
Check(Op.Neg, "-5", null, "5");
Check(Op.Neg, "0", null, "0");
Check(Op.SqrtRem, "0", null, "0", "0");
Check(Op.SqrtRem, "1", null, "1", "0");
Check(Op.SqrtRem, "2", null, "1", "1");
Check(Op.SqrtRem, "4", null, "2", "0");
ThrowsAny(Op.SqrtRem, "-4", null);
Check(Op.Pow, "2", "10", "1024");
Check(Op.Pow, "-2", "3", "-8");
Check(Op.Pow, "-2", "4", "16");
Check(Op.Pow, "5", "0", "1");
Check(Op.Pow, "-5", "1", "-5");
Check(Op.RootRem, "-30", "1", "-30", "0");
Check(Op.RootRem, "27", "1", "27", "0");
Check(Op.RootRem, "27", "2", "5", "2");
Check(Op.RootRem, "30", "3", "3", "3");
Check(Op.RootRem, "-30", "3", "-3", "-3");
Check(Op.RootRem, "27", "3", "3", "0");
Check(Op.RootRem, "-27", "3", "-3", "0");
Check(Op.RootRem, "0", "5", "0", "0");
ThrowsAny(Op.RootRem, "-30", "2"); // even degree, negative
ThrowsAny(Op.RootRem, "8", "0");   // degree must be positive
Check(Op.And, "12", "10", "8");
Check(Op.Or, "12", "10", "14");
Check(Op.Xor, "12", "10", "6");
Check(Op.Not, "0", null, "-1");
Check(Op.Not, "7", null, "-8");
Check(Op.Not, "-1", null, "0");
Check(Op.And, "-1", "5", "5");
Check(Op.Or, "-1", "5", "-1");
Check(Op.Xor, "-1", "5", "-6");
Check(Op.Shl, "5", "3", "40");
Check(Op.Shl, "-1", "5", "-32");
Check(Op.Shl, "0", "3", "0");
Check(Op.Shr, "-8", "1", "-4");
Check(Op.Shr, "-7", "1", "-4");
Check(Op.Shr, "7", "1", "3");
Check(Op.Factorial, "1", null, "1");
Check(Op.Factorial, "5", null, "120");
Check(Op.Factorial, "20", null, "2432902008176640000");
Check(Op.Fib, "0", null, "0");
Check(Op.Fib, "1", null, "1");
Check(Op.Fib, "2", null, "1");
Check(Op.Fib, "10", null, "55");
Check(Op.Fib, "50", null, "12586269025");
Check(Op.Binom, "5", "2", "10");
Check(Op.Binom, "52", "5", "2598960");
Check(Op.Binom, "100", "50", "100891344545564193334812497256");
Check(Op.Binom, "3", "5", "0"); // k > n yields zero
Check(Op.Binom, "7", "7", "1");

// ---- upper edge 10000 once each; rejections ----
Check(Op.Pow, "2", "10000", BigInteger.Pow(2, 10000).ToString());
Check(Op.Shl, "1", "10000", (BigInteger.One << 10000).ToString());
Check(Op.Shr, ((BigInteger.One << 20000) - 1).ToString(), "10000",
    ((BigInteger.One << 10000) - 1).ToString());
BigInteger f = BigInteger.One;
for (int i = 1; i <= 10000; i++) {
    f *= i;
}
Check(Op.Factorial, "10000", null, f.ToString());
Check(Op.Fib, "10000", null, Fib(10000).ToString());
Check(Op.Binom, "1000", "500", Binom(1000, 500).ToString());
ThrowsAny(Op.Factorial, "10001", null);
ThrowsAny(Op.Fib, "10001", null);
ThrowsAny(Op.Fib, "-1", null);
ThrowsAny(Op.Binom, "10001", "1");
ThrowsAny(Op.Binom, "5", "-1");
ThrowsAny(Op.Binom, "5", "10001");
ThrowsAny(Op.Pow, "2", "10001");
ThrowsAny(Op.Shl, "1", "10001");
ThrowsAny(Op.Shr, "1", "10001");
ThrowsAny(Op.RootRem, "8", "10001");

// ---- invalid inputs and contract violations ----
ThrowsAny(Op.Add, "abc", "1");
ThrowsAny(Op.Add, "", "1");
ThrowsAny(Op.Add, "12.5", "1");
ThrowsAny(Op.Add, "1 2", "1");
ThrowsAny(Op.Add, "1", null);  // binary op needs b
ThrowsAny(Op.Neg, "1", "1");   // unary op forbids b
ThrowsAny(Op.DivRem, "1", null);

// ---- 300 deterministic random 256-bit pairs vs BigInteger ----
for (int i = 0; i < 300; i++) {
    BigInteger mag = (BigInteger)Next() << 192 | (BigInteger)Next() << 128
                   | (BigInteger)Next() << 64 | (BigInteger)Next();
    BigInteger a = (Next() >> 63) == 0 ? mag : -mag;
    mag = (BigInteger)Next() << 192 | (BigInteger)Next() << 128
                   | (BigInteger)Next() << 64 | (BigInteger)Next();
    BigInteger b = (Next() >> 63) == 0 ? mag : -mag;
    if (b.Sign == 0) {
        b = BigInteger.One;
    }
    string sa = a.ToString(), sb = b.ToString();
    Check(Op.Add, sa, sb, (a + b).ToString());
    Check(Op.Sub, sa, sb, (a - b).ToString());
    Check(Op.Mul, sa, sb, (a * b).ToString());
    Check(Op.Square, sa, null, (a * a).ToString());
    Check(Op.Neg, sa, null, (-a).ToString());
    BigInteger g = BigInteger.GreatestCommonDivisor(a, b);
    Check(Op.Gcd, sa, sb, g.ToString());
    Check(Op.Lcm, sa, sb, BigInteger.Abs(a / g * b).ToString());
    Check(Op.DivRem, sa, sb, Euclid(a, b));
    Check(Op.Cmp, sa, sb, a.CompareTo(b) < 0 ? "-1" : a.CompareTo(b) > 0 ? "1" : "0");
    Check(Op.And, sa, sb, (a & b).ToString());
    Check(Op.Or, sa, sb, (a | b).ToString());
    Check(Op.Xor, sa, sb, (a ^ b).ToString());
    Check(Op.Not, sa, null, (~a).ToString());
    Check(Op.Shl, sa, "37", (a << 37).ToString());
    Check(Op.Shr, sa, "37", (a >> 37).ToString());
    Check(Op.Pow, sa, "5", BigInteger.Pow(a, 5).ToString());
    if (a.Sign >= 0) {
        BigInteger s = ISqrt(a);
        Check(Op.SqrtRem, sa, null, s.ToString(), (a - s * s).ToString());
    }
}

Console.WriteLine("C# OK");
