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

        System.out.println("Java OK");
    }
}
