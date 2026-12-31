import org.razryad.BigInt;
import org.razryad.Razryad;
import org.razryad.Razryad.Op;

import java.math.BigInteger;
import java.util.Arrays;

// RZ-Q153: thorough correctness tests for the Razryad Java adapter.
// Java 8, no dependencies, no files at runtime. Replaces the tiny smoke
// program (whose original checks are preserved first) and covers all 21
// ABI operations: signs and Euclidean divrem adjustment, invalid/domain/
// zero-divisor edges, the embedded integers.json vectors, upper-edge
// arguments (10000) once each, and 300 deterministic random 256-bit
// pairs compared against java.math.BigInteger. The random stream is a
// fixed 64-bit LCG (seed 153) shared with ExtendedProgram.cs, so both
// languages verify identical vectors. Every failed check throws
// AssertionError; the run prints "Java OK" only if everything passed.
class Test {

    private static long state = 153L;

    // Identical LCG in both languages; full 64-bit wrapping steps.
    private static long next() {
        state = state * 6364136223846793005L + 1442695040888963407L;
        return state;
    }

    // Unsigned 64-bit chunk as a non-negative BigInteger.
    private static BigInteger u64(long c) {
        return c >= 0 ? BigInteger.valueOf(c)
                      : BigInteger.valueOf(c).add(BigInteger.ONE.shiftLeft(64));
    }

    private static void check(Op op, String a, String b, String... expected) {
        String[] got = Razryad.apply(op, a, b);
        if (!Arrays.equals(got, expected)) {
            throw new AssertionError(op + " a=" + a + " b=" + b
                    + " expected " + Arrays.toString(expected)
                    + " got " + Arrays.toString(got));
        }
    }

    private static void throwsAny(Op op, String a, String b) {
        try {
            Razryad.apply(op, a, b);
        } catch (ArithmeticException expected) {
            return;
        }
        throw new AssertionError(op + " a=" + a + " b=" + b
                + " expected an exception, got none");
    }

    private static void throwsDivZero(String a, String b) {
        try {
            Razryad.apply(Op.DIVREM, a, b);
        } catch (ArithmeticException expected) {
            return;
        }
        throw new AssertionError("divrem expected ArithmeticException");
    }

    // Euclidean (q, r) with 0 <= r < |b|, normalized from BigInteger's
    // truncating divideAndRemainder rule.
    private static String[] euclid(BigInteger a, BigInteger b) {
        BigInteger r = a.mod(b.abs());
        BigInteger q = a.subtract(r).divide(b);
        return new String[] { q.toString(), r.toString() };
    }

    // Floor square root (Newton); Java 8 has no BigInteger.sqrt.
    private static BigInteger isqrt(BigInteger n) {
        if (n.signum() == 0) {
            return BigInteger.ZERO;
        }
        BigInteger x = BigInteger.ONE.shiftLeft((n.bitLength() + 1) / 2);
        while (true) {
            BigInteger y = x.add(n.divide(x)).shiftRight(1);
            if (y.compareTo(x) >= 0) {
                return x;
            }
            x = y;
        }
    }

    private static BigInteger fib(int n) {
        BigInteger a = BigInteger.ZERO, b = BigInteger.ONE;
        for (int i = 0; i < n; i++) {
            BigInteger t = a.add(b);
            a = b;
            b = t;
        }
        return a;
    }

    private static BigInteger binom(int n, int k) {
        if (k > n) {
            return BigInteger.ZERO;
        }
        k = Math.min(k, n - k);
        BigInteger acc = BigInteger.ONE;
        for (int i = 1; i <= k; i++) {
            acc = acc.multiply(BigInteger.valueOf(n - k + i))
                     .divide(BigInteger.valueOf(i));
        }
        return acc;
    }

    public static void main(String[] args) {
        // ---- original smoke checks (preserved) ----
        if (!Arrays.equals(Razryad.apply(Op.DIVREM, "-7", "-3"),
                new String[] { "3", "2" })
                || !Razryad.apply(Op.FIB, "100", null)[0]
                        .equals("354224848179261915075")) {
            throw new AssertionError("original smoke checks");
        }
        throwsDivZero("1", "0");

        // ---- integers.json vectors (embedded; KAT-verified in Python) ----
        check(Op.SQUARE, "-4294967295", null, "18446744065119617025");
        check(Op.SQUARE, "0", null, "0");
        check(Op.POW, "0", "0", "1");
        check(Op.POW, "-2", "65", "-36893488147419103232");
        throwsAny(Op.POW, "2", "-1");
        check(Op.GCD, "0", "0", "0");
        check(Op.GCD, "-84", "30", "6");
        check(Op.LCM, "-84", "30", "420");
        check(Op.LCM, "0", "0", "0");
        check(Op.ADD, "18446744073709551615", "1", "18446744073709551616");
        check(Op.SUB, "-9223372036854775808", "1", "-9223372036854775809");
        check(Op.MUL, "-4294967296", "4294967296", "-18446744073709551616");
        check(Op.DIVREM, "-7", "-3", "3", "2");
        check(Op.DIVREM, "-7", "3", "-3", "2");
        check(Op.DIVREM, "7", "-3", "-2", "1");
        throwsDivZero("0", "0");
        check(Op.SQRTREM, "27", null, "5", "2");
        check(Op.SQRTREM, "8", null, "2", "4");
        check(Op.SQRTREM, "18446744073709551616", null, "4294967296", "0");
        throwsAny(Op.SQRTREM, "-1", null);
        check(Op.FACTORIAL, "0", null, "1");
        throwsAny(Op.FACTORIAL, "-1", null);
        check(Op.FACTORIAL, "100", null,
                "93326215443944152681699238856266700490715968264381"
                + "62146859296389521759999322991560894146397615651828625"
                + "3697920827223758251185210916864000000000000000000000000");

        // ---- signs and Euclidean adjustment ----
        check(Op.ADD, "7", "3", "10");
        check(Op.ADD, "-7", "-3", "-10");
        check(Op.ADD, "-7", "3", "-4");
        check(Op.ADD, "7", "-3", "4");
        check(Op.ADD, "0", "0", "0");
        check(Op.SUB, "3", "7", "-4");
        check(Op.SUB, "-3", "-7", "4");
        check(Op.SUB, "7", "-3", "10");
        check(Op.SUB, "0", "-5", "5");
        check(Op.MUL, "-7", "3", "-21");
        check(Op.MUL, "7", "-3", "-21");
        check(Op.MUL, "-7", "-3", "21");
        check(Op.MUL, "0", "5", "0");
        check(Op.SQUARE, "-7", null, "49");
        check(Op.DIVREM, "7", "3", "2", "1");
        check(Op.DIVREM, "7", "1", "7", "0");
        check(Op.DIVREM, "-7", "-1", "7", "0");
        check(Op.DIVREM, "0", "5", "0", "0");
        check(Op.DIVREM, "0", "-5", "0", "0");
        check(Op.GCD, "12", "18", "6");
        check(Op.GCD, "-12", "18", "6");
        check(Op.GCD, "12", "-18", "6");
        check(Op.GCD, "-12", "-18", "6");
        check(Op.GCD, "0", "5", "5");
        check(Op.GCD, "5", "0", "5");
        check(Op.GCD, "7", "13", "1");
        check(Op.LCM, "4", "6", "12");
        check(Op.LCM, "-4", "6", "12");
        check(Op.LCM, "4", "-6", "12");
        check(Op.LCM, "-4", "-6", "12");
        check(Op.LCM, "0", "5", "0");
        check(Op.LCM, "7", "13", "91");
        check(Op.CMP, "5", "3", "1");
        check(Op.CMP, "3", "5", "-1");
        check(Op.CMP, "4", "4", "0");
        check(Op.CMP, "-1", "1", "-1");
        check(Op.CMP, "1", "-1", "1");
        check(Op.CMP, "0", "0", "0");
        check(Op.CMP, "-5", "-3", "-1");
        check(Op.CMP, "0", "-1", "1");
        check(Op.CMP, "0", "1", "-1");
        check(Op.NEG, "5", null, "-5");
        check(Op.NEG, "-5", null, "5");
        check(Op.NEG, "0", null, "0");
        check(Op.SQRTREM, "0", null, "0", "0");
        check(Op.SQRTREM, "1", null, "1", "0");
        check(Op.SQRTREM, "2", null, "1", "1");
        check(Op.SQRTREM, "4", null, "2", "0");
        throwsAny(Op.SQRTREM, "-4", null);
        check(Op.POW, "2", "10", "1024");
        check(Op.POW, "-2", "3", "-8");
        check(Op.POW, "-2", "4", "16");
        check(Op.POW, "5", "0", "1");
        check(Op.POW, "-5", "1", "-5");
        check(Op.ROOTREM, "-30", "1", "-30", "0");
        check(Op.ROOTREM, "27", "1", "27", "0");
        check(Op.ROOTREM, "27", "2", "5", "2");
        check(Op.ROOTREM, "30", "3", "3", "3");
        check(Op.ROOTREM, "-30", "3", "-3", "-3");
        check(Op.ROOTREM, "27", "3", "3", "0");
        check(Op.ROOTREM, "-27", "3", "-3", "0");
        check(Op.ROOTREM, "0", "5", "0", "0");
        throwsAny(Op.ROOTREM, "-30", "2"); // even degree, negative
        throwsAny(Op.ROOTREM, "8", "0");   // degree must be positive
        check(Op.AND, "12", "10", "8");
        check(Op.OR, "12", "10", "14");
        check(Op.XOR, "12", "10", "6");
        check(Op.NOT, "0", null, "-1");
        check(Op.NOT, "7", null, "-8");
        check(Op.NOT, "-1", null, "0");
        check(Op.AND, "-1", "5", "5");
        check(Op.OR, "-1", "5", "-1");
        check(Op.XOR, "-1", "5", "-6");
        check(Op.SHL, "5", "3", "40");
        check(Op.SHL, "-1", "5", "-32");
        check(Op.SHL, "0", "3", "0");
        check(Op.SHR, "-8", "1", "-4");
        check(Op.SHR, "-7", "1", "-4");
        check(Op.SHR, "7", "1", "3");
        check(Op.FACTORIAL, "1", null, "1");
        check(Op.FACTORIAL, "5", null, "120");
        check(Op.FACTORIAL, "20", null, "2432902008176640000");
        check(Op.FIB, "0", null, "0");
        check(Op.FIB, "1", null, "1");
        check(Op.FIB, "2", null, "1");
        check(Op.FIB, "10", null, "55");
        check(Op.FIB, "50", null, "12586269025");
        check(Op.BINOM, "5", "2", "10");
        check(Op.BINOM, "52", "5", "2598960");
        check(Op.BINOM, "100", "50", "100891344545564193334812497256");
        check(Op.BINOM, "3", "5", "0"); // k > n yields zero
        check(Op.BINOM, "7", "7", "1");

        // ---- upper edge 10000 once each; rejections ----
        check(Op.POW, "2", "10000",
                BigInteger.ONE.shiftLeft(10000).toString());
        check(Op.SHL, "1", "10000", BigInteger.ONE.shiftLeft(10000).toString());
        BigInteger big20k = BigInteger.ONE.shiftLeft(20000)
                .subtract(BigInteger.ONE);
        check(Op.SHR, big20k.toString(), "10000",
                BigInteger.ONE.shiftLeft(10000).subtract(BigInteger.ONE)
                        .toString());
        BigInteger f = BigInteger.ONE;
        for (int i = 1; i <= 10000; i++) {
            f = f.multiply(BigInteger.valueOf(i));
        }
        check(Op.FACTORIAL, "10000", null, f.toString());
        check(Op.FIB, "10000", null, fib(10000).toString());
        check(Op.BINOM, "1000", "500", binom(1000, 500).toString());
        throwsAny(Op.FACTORIAL, "10001", null);
        throwsAny(Op.FIB, "10001", null);
        throwsAny(Op.FIB, "-1", null);
        throwsAny(Op.BINOM, "10001", "1");
        throwsAny(Op.BINOM, "5", "-1");
        throwsAny(Op.BINOM, "5", "10001");
        throwsAny(Op.POW, "2", "10001");
        throwsAny(Op.SHL, "1", "10001");
        throwsAny(Op.SHR, "1", "10001");
        throwsAny(Op.ROOTREM, "8", "10001");

        // ---- invalid inputs and contract violations ----
        throwsAny(Op.ADD, "abc", "1");
        throwsAny(Op.ADD, "", "1");
        throwsAny(Op.ADD, "12.5", "1");
        throwsAny(Op.ADD, "1 2", "1");
        throwsAny(Op.ADD, "1", null);  // binary op needs b
        throwsAny(Op.NEG, "1", "1");   // unary op forbids b
        throwsAny(Op.DIVREM, "1", null);

        // ---- 300 deterministic random 256-bit pairs vs BigInteger ----
        for (int i = 0; i < 300; i++) {
            BigInteger mag = u64(next()).shiftLeft(192)
                    .or(u64(next()).shiftLeft(128))
                    .or(u64(next()).shiftLeft(64))
                    .or(u64(next()));
            BigInteger a = next() >= 0 ? mag : mag.negate();
            mag = u64(next()).shiftLeft(192)
                    .or(u64(next()).shiftLeft(128))
                    .or(u64(next()).shiftLeft(64))
                    .or(u64(next()));
            BigInteger b = next() >= 0 ? mag : mag.negate();
            if (b.signum() == 0) {
                b = BigInteger.ONE;
            }
            String as = a.toString(), bs = b.toString();
            check(Op.ADD, as, bs, a.add(b).toString());
            check(Op.SUB, as, bs, a.subtract(b).toString());
            check(Op.MUL, as, bs, a.multiply(b).toString());
            check(Op.SQUARE, as, null, a.multiply(a).toString());
            check(Op.NEG, as, null, a.negate().toString());
            check(Op.GCD, as, bs, a.gcd(b).toString());
            check(Op.LCM, as, bs,
                    a.divide(a.gcd(b)).multiply(b).abs().toString());
            check(Op.DIVREM, as, bs, euclid(a, b));
            check(Op.CMP, as, bs, a.compareTo(b) < 0 ? "-1"
                    : a.compareTo(b) > 0 ? "1" : "0");
            check(Op.AND, as, bs, a.and(b).toString());
            check(Op.OR, as, bs, a.or(b).toString());
            check(Op.XOR, as, bs, a.xor(b).toString());
            check(Op.NOT, as, null, a.not().toString());
            check(Op.SHL, as, "37", a.shiftLeft(37).toString());
            check(Op.SHR, as, "37", a.shiftRight(37).toString());
            check(Op.POW, as, "5", a.pow(5).toString());
            if (a.signum() >= 0) {
                BigInteger s = isqrt(a);
                check(Op.SQRTREM, as, null, s.toString(),
                        a.subtract(s.multiply(s)).toString());
            }
        }

        {
            final BigInt a7 = new BigInt("7");
            final BigInt b3 = new BigInt("3");
            final BigInt b10 = new BigInt("10");

            // long and string constructors
            if (!new BigInt(45L).toString().equals("45")
                    || !new BigInt(-45L).toString().equals("-45"))
                throw new AssertionError("ctor long");

            // add / subtract / multiply, sign combinations
            if (!a7.add(b3).toString().equals("10")) throw new AssertionError("add");
            if (!new BigInt("-7").add(new BigInt("-3")).toString().equals("-10"))
                throw new AssertionError("add--");
            if (!a7.subtract(b3).toString().equals("4")) throw new AssertionError("sub");
            if (!new BigInt("-9223372036854775808").subtract(new BigInt(1))
                    .toString().equals("-9223372036854775809"))
                throw new AssertionError("sub-");
            if (!new BigInt("-7").multiply(b3).toString().equals("-21"))
                throw new AssertionError("mul");
            if (!new BigInt("-4294967296").multiply(new BigInt("-4294967296"))
                    .toString().equals("18446744073709551616"))
                throw new AssertionError("mul--");

            // gcd / lcm (always nonnegative results)
            if (!new BigInt("-84").gcd(new BigInt("30")).toString().equals("6"))
                throw new AssertionError("gcd");
            if (!new BigInt("0").gcd(new BigInt("5")).toString().equals("5"))
                throw new AssertionError("gcd0");
            if (!new BigInt("-4").lcm(new BigInt("6")).toString().equals("12"))
                throw new AssertionError("lcm");
            if (!new BigInt("0").lcm(new BigInt("5")).toString().equals("0"))
                throw new AssertionError("lcm0");

            // and / or / xor: two's complement with infinite sign extension
            if (!new BigInt("12").and(b10).toString().equals("8"))
                throw new AssertionError("and");
            if (!new BigInt("-1").and(new BigInt("5")).toString().equals("5"))
                throw new AssertionError("and-");
            if (!new BigInt("12").or(b10).toString().equals("14"))
                throw new AssertionError("or");
            if (!new BigInt("-1").or(new BigInt("5")).toString().equals("-1"))
                throw new AssertionError("or-");
            if (!new BigInt("12").xor(b10).toString().equals("6"))
                throw new AssertionError("xor");
            if (!new BigInt("-1").xor(new BigInt("5")).toString().equals("-6"))
                throw new AssertionError("xor-");

            // negate / square / not
            if (!a7.negate().toString().equals("-7")) throw new AssertionError("neg");
            if (!new BigInt("-7").negate().toString().equals("7"))
                throw new AssertionError("neg-");
            if (!new BigInt("0").negate().toString().equals("0"))
                throw new AssertionError("neg0");
            if (!new BigInt("-7").square().toString().equals("49"))
                throw new AssertionError("square");
            if (!new BigInt("-4294967295").square()
                    .toString().equals("18446744065119617025"))
                throw new AssertionError("square-");
            if (!new BigInt("0").not().toString().equals("-1"))
                throw new AssertionError("not0");
            if (!new BigInt("7").not().toString().equals("-8"))
                throw new AssertionError("not7");
            if (!new BigInt("-1").not().toString().equals("0"))
                throw new AssertionError("not-");

            // factorial / fibonacci (argument is the receiver value)
            if (!new BigInt("0").factorial().toString().equals("1"))
                throw new AssertionError("fact0");
            if (!new BigInt("5").factorial().toString().equals("120"))
                throw new AssertionError("fact5");
            if (!new BigInt("20").factorial()
                    .toString().equals("2432902008176640000"))
                throw new AssertionError("fact20");
            if (!new BigInt("0").fibonacci().toString().equals("0"))
                throw new AssertionError("fib0");
            if (!new BigInt("10").fibonacci().toString().equals("55"))
                throw new AssertionError("fib10");
            if (!new BigInt("100").fibonacci()
                    .toString().equals("354224848179261915075"))
                throw new AssertionError("fib100");

            // shiftLeft / shiftRight (right is floor, sign-round-down)
            if (!new BigInt("5").shiftLeft(3).toString().equals("40"))
                throw new AssertionError("shl");
            if (!new BigInt("-1").shiftLeft(5).toString().equals("-32"))
                throw new AssertionError("shl-");
            if (!new BigInt("-8").shiftRight(1).toString().equals("-4"))
                throw new AssertionError("shr-");
            if (!new BigInt("-7").shiftRight(1).toString().equals("-4"))
                throw new AssertionError("shr--");
            if (!new BigInt("7").shiftRight(1).toString().equals("3"))
                throw new AssertionError("shr+");

            // pow / binomial
            if (!new BigInt("2").pow(10).toString().equals("1024"))
                throw new AssertionError("pow");
            if (!new BigInt("-2").pow(3).toString().equals("-8"))
                throw new AssertionError("pow-");
            if (!new BigInt("5").pow(0).toString().equals("1"))
                throw new AssertionError("pow0");
            if (!new BigInt("5").binomial(2).toString().equals("10"))
                throw new AssertionError("binom");
            if (!new BigInt("52").binomial(5).toString().equals("2598960"))
                throw new AssertionError("binom52");
            if (!new BigInt("100").binomial(50)
                    .toString().equals("100891344545564193334812497256"))
                throw new AssertionError("binom100");
            if (!new BigInt("3").binomial(5).toString().equals("0"))
                throw new AssertionError("binom k>n");

            // compareTo
            if (a7.compareTo(b3) <= 0 || b3.compareTo(a7) >= 0
                    || a7.compareTo(new BigInt("7")) != 0)
                throw new AssertionError("cmp");
            if (new BigInt("-1").compareTo(new BigInt("1")) >= 0)
                throw new AssertionError("cmp-");

            // divRem: Euclidean pair (first, second), r >= 0 always
            if (!a7.divRem(b3).first.toString().equals("2")
                    || !a7.divRem(b3).second.toString().equals("1"))
                throw new AssertionError("divrem++");
            if (!new BigInt("-7").divRem(new BigInt("-3")).first.toString().equals("3")
                    || !new BigInt("-7").divRem(new BigInt("-3")).second.toString().equals("2"))
                throw new AssertionError("divrem--");
            if (!new BigInt("-7").divRem(b3).first.toString().equals("-3")
                    || !new BigInt("-7").divRem(b3).second.toString().equals("2"))
                throw new AssertionError("divrem-+");
            if (!a7.divRem(new BigInt("-3")).first.toString().equals("-2")
                    || !a7.divRem(new BigInt("-3")).second.toString().equals("1"))
                throw new AssertionError("divrem+-");

            // rootRem: pair (first, second); negative odd-degree cases
            if (!new BigInt("27").rootRem(2).first.toString().equals("5")
                    || !new BigInt("27").rootRem(2).second.toString().equals("2"))
                throw new AssertionError("rootrem2");
            if (!new BigInt("30").rootRem(3).first.toString().equals("3")
                    || !new BigInt("30").rootRem(3).second.toString().equals("3"))
                throw new AssertionError("rootrem3");
            if (!new BigInt("-30").rootRem(3).first.toString().equals("-3")
                    || !new BigInt("-30").rootRem(3).second.toString().equals("-3"))
                throw new AssertionError("rootrem-3");
            if (!new BigInt("-27").rootRem(3).first.toString().equals("-3")
                    || !new BigInt("-27").rootRem(3).second.toString().equals("0"))
                throw new AssertionError("rootrem--3");

            // sqrtRem: pair (first, second); perfect square at 2^64
            if (!new BigInt("27").sqrtRem().first.toString().equals("5")
                    || !new BigInt("27").sqrtRem().second.toString().equals("2"))
                throw new AssertionError("sqrtrem27");
            if (!new BigInt("18446744073709551616").sqrtRem().first.toString().equals("4294967296")
                    || !new BigInt("18446744073709551616").sqrtRem().second.toString().equals("0"))
                throw new AssertionError("sqrtrem2^64");

            // immutability: every operation leaves the receiver untouched
            BigInt imm = new BigInt("7");
            imm.add(b3);
            imm.subtract(b3);
            imm.multiply(b3);
            imm.negate();
            imm.square();
            imm.not();
            imm.shiftLeft(3);
            imm.shiftRight(1);
            imm.divRem(b3);
            imm.sqrtRem();
            if (!imm.toString().equals("7"))
                throw new AssertionError("immutability");

            BigInt huge = new BigInt(2).pow(10000);
            if (!huge.shiftLeft(1).toString().equals(BigInteger.ONE.shiftLeft(10001).toString()))
                throw new AssertionError("large shift");
            BigInt zero = new BigInt("-000");
            if (!zero.equals(new BigInt(0)) || zero.hashCode()!=new BigInt(0).hashCode()
                    || !new BigInt("-0007").equals(new BigInt(-7)))
                throw new AssertionError("canonical form");
            try { new BigInt("+1"); throw new AssertionError("invalid input"); }
            catch (NumberFormatException expected) {}
            try { a7.pow(10001); throw new AssertionError("exponent limit"); }
            catch (ArithmeticException expected) {}
            try { a7.divRem(zero); throw new AssertionError("zero divisor"); }
            catch (ArithmeticException expected) {}
        }
        {
            // close twice: idempotent, the second close must not throw
            BigInt a = new BigInt("7");
            a.close();
            a.close();

            // use after close: toString must throw IllegalStateException
            try {
                a.toString();
                throw new AssertionError("use after close");
            } catch (IllegalStateException expected) {}

            // pair survives input disposal
            BigInt.Pair p;
            try (BigInt x = new BigInt("27"); BigInt y = new BigInt("3")) {
                p = x.divRem(y);            // 27 / 3 = 9 r 0 (Euclidean)
            }
            if (!p.first.toString().equals("9") || !p.second.toString().equals("0"))
                throw new AssertionError("pair after disposal");

            // GC during a long add chain; exact result must survive
            BigInt acc = new BigInt("0");
            for (int i = 1; i <= 200; i++) {
                acc = acc.add(new BigInt(Integer.toString(i)));
                if (i % 50 == 0) {
                    System.gc();
                    acc = acc.add(new BigInt("0"));   // keep chain live across GC
                }
            }
            if (!acc.toString().equals("20100"))      // 1 + 2 + ... + 200
                throw new AssertionError("add chain after GC");
            p.close(); acc.close();
        }
        // The operation may finish before close or reject a closed input.
        for (int attempt = 0; attempt < 20; attempt++) {
            final BigInt shared = new BigInt(37);
            java.util.concurrent.FutureTask<Void> task = new java.util.concurrent.FutureTask<>(() -> {
                for (int i = 0; i < 500; i++) {
                    try (BigInt x = shared.add(shared)) {
                        if (!x.toString().equals("74")) throw new AssertionError("borrow");
                    } catch (IllegalStateException closed) { break; }
                }
                return null;
            });
            new Thread(task).start();
            Thread.yield();
            shared.close();
            try { task.get(5, java.util.concurrent.TimeUnit.SECONDS); }
            catch (Exception ex) { throw new AssertionError(ex); }
        }
        for (int bits : new int[]{0, 7, 8, 31, 32, 63, 64, 255, 4096}) {
            for (int sign : new int[]{-1, 0, 1}) {
                BigInteger v = BigInteger.valueOf(sign).shiftLeft(bits);
                byte[] expected = new byte[sign == 0 ? 1 : 2 + bits/8];
                expected[0] = (byte)sign;
                if (sign != 0) expected[1] = (byte)(1 << (bits%8));
                try (BigInt x = BigInt.fromBytes(expected); BigInt y = new BigInt(v.toString())) {
                    if (!x.equals(y) || !Arrays.equals(expected, y.toBytes()))
                        throw new AssertionError("binary " + bits);
                }
            }
        }
        for (byte[] bad : new byte[][]{{}, {0,0}, {1}, {-1,0}, {1,0,1}, {2,3}}) {
            try { BigInt.fromBytes(bad).close(); throw new AssertionError("invalid bytes"); }
            catch (NumberFormatException expected) {}
        }
        for (int k = 0; k <= 256; k++) {
            for (int sign : new int[]{-1, 1}) {
                BigInteger v = BigInteger.ONE.shiftLeft(k).multiply(BigInteger.valueOf(sign));
                byte[] be = v.toByteArray();
                byte[] le = new byte[be.length + 2];
                Arrays.fill(le, (byte)(sign < 0 ? -1 : 0));
                for (int i=0; i<be.length; i++) le[i] = be[be.length-1-i];
                try (BigInt x = BigInt.fromHex(v.toString(16));
                     BigInt y = BigInt.fromRaw(le, java.nio.ByteOrder.LITTLE_ENDIAN, true)) {
                    if (!x.equals(y) || !x.toHex().equals(v.toString(16))
                            || !Arrays.equals(be, x.toRaw(java.nio.ByteOrder.BIG_ENDIAN,true,0))
                            || !Arrays.equals(le, x.toRaw(java.nio.ByteOrder.LITTLE_ENDIAN,true,le.length)))
                        throw new AssertionError("raw " + k);
                }
            }
        }
        try (BigInt x = BigInt.fromHex("0X080")) {
            try { x.toRaw(java.nio.ByteOrder.BIG_ENDIAN,true,1); throw new AssertionError(); }
            catch (ArithmeticException expected) {}
        }
        System.out.println("Java OK");
    }
}
