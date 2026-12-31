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

{
    var a7 = new BigInt("7");
    var b3 = new BigInt("3");
    var b10 = new BigInt("10");

    // long and string constructors
    if (new BigInt(45L).ToString() != "45" || new BigInt(-45L).ToString() != "-45")
        throw new Exception("ctor long");

    // add / subtract / multiply, sign combinations
    if (a7.Add(b3).ToString() != "10") throw new Exception("add");
    if (new BigInt("-7").Add(new BigInt("-3")).ToString() != "-10")
        throw new Exception("add--");
    if (a7.Subtract(b3).ToString() != "4") throw new Exception("sub");
    if (new BigInt("-9223372036854775808").Subtract(new BigInt(1))
            .ToString() != "-9223372036854775809")
        throw new Exception("sub-");
    if (new BigInt("-7").Multiply(b3).ToString() != "-21")
        throw new Exception("mul");
    if (new BigInt("-4294967296").Multiply(new BigInt("-4294967296"))
            .ToString() != "18446744073709551616")
        throw new Exception("mul--");

    // gcd / lcm (always nonnegative results)
    if (new BigInt("-84").Gcd(new BigInt("30")).ToString() != "6")
        throw new Exception("gcd");
    if (new BigInt("0").Gcd(new BigInt("5")).ToString() != "5")
        throw new Exception("gcd0");
    if (new BigInt("-4").Lcm(new BigInt("6")).ToString() != "12")
        throw new Exception("lcm");
    if (new BigInt("0").Lcm(new BigInt("5")).ToString() != "0")
        throw new Exception("lcm0");

    // and / or / xor: two's complement with infinite sign extension
    if (new BigInt("12").And(b10).ToString() != "8") throw new Exception("and");
    if (new BigInt("-1").And(new BigInt("5")).ToString() != "5")
        throw new Exception("and-");
    if (new BigInt("12").Or(b10).ToString() != "14") throw new Exception("or");
    if (new BigInt("-1").Or(new BigInt("5")).ToString() != "-1")
        throw new Exception("or-");
    if (new BigInt("12").Xor(b10).ToString() != "6") throw new Exception("xor");
    if (new BigInt("-1").Xor(new BigInt("5")).ToString() != "-6")
        throw new Exception("xor-");

    // negate / square / not
    if (a7.Negate().ToString() != "-7") throw new Exception("neg");
    if (new BigInt("-7").Negate().ToString() != "7") throw new Exception("neg-");
    if (new BigInt("0").Negate().ToString() != "0") throw new Exception("neg0");
    if (new BigInt("-7").Square().ToString() != "49") throw new Exception("square");
    if (new BigInt("-4294967295").Square().ToString() != "18446744065119617025")
        throw new Exception("square-");
    if (new BigInt("0").Not().ToString() != "-1") throw new Exception("not0");
    if (new BigInt("7").Not().ToString() != "-8") throw new Exception("not7");
    if (new BigInt("-1").Not().ToString() != "0") throw new Exception("not-");

    // factorial / fibonacci (argument is the receiver value)
    if (new BigInt("0").Factorial().ToString() != "1") throw new Exception("fact0");
    if (new BigInt("5").Factorial().ToString() != "120") throw new Exception("fact5");
    if (new BigInt("20").Factorial().ToString() != "2432902008176640000")
        throw new Exception("fact20");
    if (new BigInt("0").Fibonacci().ToString() != "0") throw new Exception("fib0");
    if (new BigInt("10").Fibonacci().ToString() != "55") throw new Exception("fib10");
    if (new BigInt("100").Fibonacci().ToString() != "354224848179261915075")
        throw new Exception("fib100");

    // shiftLeft / shiftRight (right is floor, sign-round-down)
    if (new BigInt("5").ShiftLeft(3).ToString() != "40") throw new Exception("shl");
    if (new BigInt("-1").ShiftLeft(5).ToString() != "-32") throw new Exception("shl-");
    if (new BigInt("-8").ShiftRight(1).ToString() != "-4") throw new Exception("shr-");
    if (new BigInt("-7").ShiftRight(1).ToString() != "-4") throw new Exception("shr--");
    if (new BigInt("7").ShiftRight(1).ToString() != "3") throw new Exception("shr+");

    // pow / binomial
    if (new BigInt("2").Pow(10).ToString() != "1024") throw new Exception("pow");
    if (new BigInt("-2").Pow(3).ToString() != "-8") throw new Exception("pow-");
    if (new BigInt("5").Pow(0).ToString() != "1") throw new Exception("pow0");
    if (new BigInt("5").Binomial(2).ToString() != "10") throw new Exception("binom");
    if (new BigInt("52").Binomial(5).ToString() != "2598960") throw new Exception("binom52");
    if (new BigInt("100").Binomial(50).ToString() != "100891344545564193334812497256")
        throw new Exception("binom100");
    if (new BigInt("3").Binomial(5).ToString() != "0") throw new Exception("binom k>n");

    // CompareTo
    if (a7.CompareTo(b3) <= 0 || b3.CompareTo(a7) >= 0
            || a7.CompareTo(new BigInt("7")) != 0)
        throw new Exception("cmp");
    if (new BigInt("-1").CompareTo(new BigInt("1")) >= 0)
        throw new Exception("cmp-");

    // DivRem: Euclidean named tuple (First, Second), r >= 0 always
    var dr = a7.DivRem(b3);
    if (dr.First.ToString() != "2" || dr.Second.ToString() != "1")
        throw new Exception("divrem++");
    var dr2 = new BigInt("-7").DivRem(new BigInt("-3"));
    if (dr2.First.ToString() != "3" || dr2.Second.ToString() != "2")
        throw new Exception("divrem--");
    var dr3 = new BigInt("-7").DivRem(b3);
    if (dr3.First.ToString() != "-3" || dr3.Second.ToString() != "2")
        throw new Exception("divrem-+");
    var dr4 = a7.DivRem(new BigInt("-3"));
    if (dr4.First.ToString() != "-2" || dr4.Second.ToString() != "1")
        throw new Exception("divrem+-");

    // RootRem: named tuple (First, Second); negative odd-degree cases
    var rr = new BigInt("27").RootRem(2);
    if (rr.First.ToString() != "5" || rr.Second.ToString() != "2")
        throw new Exception("rootrem2");
    var rr2 = new BigInt("30").RootRem(3);
    if (rr2.First.ToString() != "3" || rr2.Second.ToString() != "3")
        throw new Exception("rootrem3");
    var rr3 = new BigInt("-30").RootRem(3);
    if (rr3.First.ToString() != "-3" || rr3.Second.ToString() != "-3")
        throw new Exception("rootrem-3");
    var rr4 = new BigInt("-27").RootRem(3);
    if (rr4.First.ToString() != "-3" || rr4.Second.ToString() != "0")
        throw new Exception("rootrem--3");

    // SqrtRem: named tuple (First, Second); perfect square at 2^64
    var sr = new BigInt("27").SqrtRem();
    if (sr.First.ToString() != "5" || sr.Second.ToString() != "2")
        throw new Exception("sqrtrem27");
    var sr2 = new BigInt("18446744073709551616").SqrtRem();
    if (sr2.First.ToString() != "4294967296" || sr2.Second.ToString() != "0")
        throw new Exception("sqrtrem2^64");

    // immutability: every operation leaves the receiver untouched
    var imm = new BigInt("7");
    imm.Add(b3);
    imm.Subtract(b3);
    imm.Multiply(b3);
    imm.Negate();
    imm.Square();
    imm.Not();
    imm.ShiftLeft(3);
    imm.ShiftRight(1);
    imm.DivRem(b3);
    imm.SqrtRem();
    if (imm.ToString() != "7") throw new Exception("immutability");

    var huge = new BigInt(2).Pow(10000);
    if ((huge << 1).ToString() != (BigInteger.One << 10001).ToString())
        throw new Exception("large shift");
    var zero = new BigInt("-000");
    if (zero != new BigInt(0) || zero.GetHashCode() != new BigInt(0).GetHashCode()
        || new BigInt("-0007") != -a7) throw new Exception("canonical form");
    if (-a7 / b3 != -b3 || -a7 % b3 != new BigInt(2) || a7 + b3 != b10 ||
        a7 * b3 - a7 != new BigInt(14) || ~(a7 & b3) != new BigInt(-4) ||
        (a7 ^ b3) != new BigInt(4) || (a7 | b3) != a7 || (-a7 >> 1) != new BigInt(-4) ||
        a7 <= b3 || a7 >= b10 || a7 < b3 || b3 > a7) throw new Exception("operators");
    try { _ = new BigInt("+1"); throw new Exception("invalid input"); }
    catch (FormatException) {}
    try { a7.Pow(10001); throw new Exception("exponent limit"); }
    catch (ArithmeticException) {}
    try { _ = a7 / zero; throw new Exception("zero divisor"); }
    catch (DivideByZeroException) {}
}
{
    // Dispose twice: idempotent, the second Dispose must not throw
    var a = new BigInt("7");
    a.Dispose();
    a.Dispose();

    // use after dispose: ToString must throw ObjectDisposedException
    try {
        _ = a.ToString();
        throw new Exception("use after dispose");
    } catch (ObjectDisposedException) {}

    // pair survives input disposal
    (BigInt First, BigInt Second) p;
    using (var x = new BigInt("27"))
    using (var y = new BigInt("3")) {
        p = x.DivRem(y);            // 27 / 3 = 9 r 0 (Euclidean)
    }
    if (p.First.ToString() != "9" || p.Second.ToString() != "0")
        throw new Exception("pair after disposal");

    // GC during a long add chain; exact result must survive
    var acc = new BigInt("0");
    for (int i = 1; i <= 200; i++) {
        acc = acc.Add(new BigInt(i.ToString()));
        if (i % 50 == 0) {
            GC.Collect();
            GC.WaitForPendingFinalizers();
            acc = acc.Add(new BigInt("0"));   // keep chain live across GC
        }
    }
    if (acc.ToString() != "20100")            // 1 + 2 + ... + 200
        throw new Exception("add chain after GC");
    p.First.Dispose(); p.Second.Dispose(); acc.Dispose();
}
for (int attempt = 0; attempt < 20; attempt++) {
    var shared = new BigInt(37);
    var task = System.Threading.Tasks.Task.Run(() => {
        for (int i = 0; i < 500; i++) {
            try {
                using var result = shared + shared;
                if (result.ToString() != "74") throw new Exception("borrow");
            } catch (ObjectDisposedException) { break; }
        }
    });
    System.Threading.Thread.Yield();
    shared.Dispose();
    if (!task.Wait(TimeSpan.FromSeconds(5))) throw new Exception("dispose timeout");
}
foreach (int bits in new[] {0,7,8,31,32,63,64,255,4096}) {
    foreach (int sign in new[] {-1,0,1}) {
        var v = new BigInteger(sign) << bits;
        var expected = new byte[sign == 0 ? 1 : 2 + bits/8];
        expected[0] = unchecked((byte)sign);
        if (sign != 0) expected[1] = (byte)(1 << (bits%8));
        using var decoded = BigInt.FromBytes(expected);
        using var original = new BigInt(v.ToString());
        if (decoded != original || !expected.SequenceEqual(original.ToBytes()))
            throw new Exception("binary " + bits);
    }
}
foreach (byte[] bad in new byte[][] { [], [0,0], [1], [255,0], [1,0,1], [2,3] }) {
    try { BigInt.FromBytes(bad).Dispose(); throw new Exception("invalid bytes"); }
    catch (FormatException) {}
}
for (int k=0; k<=256; ++k) {
    foreach (int sign in new[] {-1,1}) {
        var v = new BigInteger(sign) << k;
        byte[] minimal = v.ToByteArray();
        byte[] padded = minimal.Concat(new byte[] {sign < 0 ? (byte)255 : (byte)0}).ToArray();
        using var x = BigInt.FromRaw(padded, littleEndian:true, signed:true);
        using var y = BigInt.FromHex(x.ToHex());
        if (x != y || x.ToString() != v.ToString()
            || !x.ToRaw(signed:true).SequenceEqual(v.ToByteArray(isBigEndian:true))
            || !x.ToRaw(padded.Length,true,true).SequenceEqual(padded))
            throw new Exception("raw " + k);
    }
}
using (var boundary = BigInt.FromHex("0x80")) {
    try { boundary.ToRaw(1,signed:true); throw new Exception("truncation"); }
    catch (OverflowException) {}
}
Console.WriteLine("C# OK");
