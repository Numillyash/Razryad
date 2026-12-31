package org.razryad;

import java.util.Objects;
import org.razryad.Razryad.Op;

/** Immutable integer. Only canonical decimal text survives a JNI call. */
public final class BigInt implements Comparable<BigInt> {
    private final String value;

    public BigInt(long x) { value = Long.toString(x); }

    public BigInt(String text) {
        Objects.requireNonNull(text, "text");
        int start = text.startsWith("-") ? 1 : 0;
        if (start == text.length()) throw new NumberFormatException("Missing digits");
        for (int i = start; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c < '0' || c > '9') throw new NumberFormatException("Expected ASCII digits");
        }
        int i = start;
        while (i < text.length() && text.charAt(i) == '0') i++;
        value = i == text.length() ? "0" : (start == 1 ? "-" : "") + text.substring(i);
    }

    public static final class Pair {
        public final BigInt first;
        public final BigInt second;
        private Pair(String[] parts) {
            first = new BigInt(parts[0]);
            second = new BigInt(parts[1]);
        }
    }

    @Override public String toString() { return value; }
    @Override public int hashCode() { return value.hashCode(); }
    @Override public boolean equals(Object other) {
        return other instanceof BigInt && value.equals(((BigInt) other).value);
    }
    @Override public int compareTo(BigInt other) {
        return Integer.parseInt(Razryad.apply(Op.CMP, value, other.value)[0]);
    }

    public BigInt add(BigInt other) {
        return new BigInt(Razryad.apply(Op.ADD, value, other.value)[0]);
    }
    public BigInt subtract(BigInt other) {
        return new BigInt(Razryad.apply(Op.SUB, value, other.value)[0]);
    }
    public BigInt multiply(BigInt other) {
        return new BigInt(Razryad.apply(Op.MUL, value, other.value)[0]);
    }
    public BigInt gcd(BigInt other) {
        return new BigInt(Razryad.apply(Op.GCD, value, other.value)[0]);
    }
    public BigInt lcm(BigInt other) {
        return new BigInt(Razryad.apply(Op.LCM, value, other.value)[0]);
    }
    public BigInt and(BigInt other) {
        return new BigInt(Razryad.apply(Op.AND, value, other.value)[0]);
    }
    public BigInt or(BigInt other) {
        return new BigInt(Razryad.apply(Op.OR, value, other.value)[0]);
    }
    public BigInt xor(BigInt other) {
        return new BigInt(Razryad.apply(Op.XOR, value, other.value)[0]);
    }
    public BigInt negate() {
        return new BigInt(Razryad.apply(Op.NEG, value, null)[0]);
    }
    public BigInt not() {
        return new BigInt(Razryad.apply(Op.NOT, value, null)[0]);
    }
    public BigInt square() {
        return new BigInt(Razryad.apply(Op.SQUARE, value, null)[0]);
    }
    public BigInt factorial() {
        return new BigInt(Razryad.apply(Op.FACTORIAL, value, null)[0]);
    }
    public BigInt fibonacci() {
        return new BigInt(Razryad.apply(Op.FIB, value, null)[0]);
    }
    public BigInt shiftLeft(int k) {
        return new BigInt(Razryad.apply(Op.SHL, value, Integer.toString(k))[0]);
    }
    public BigInt shiftRight(int k) {
        return new BigInt(Razryad.apply(Op.SHR, value, Integer.toString(k))[0]);
    }
    public BigInt pow(int k) {
        return new BigInt(Razryad.apply(Op.POW, value, Integer.toString(k))[0]);
    }
    public BigInt binomial(int k) {
        return new BigInt(Razryad.apply(Op.BINOM, value, Integer.toString(k))[0]);
    }
    public Pair divRem(BigInt other) {
        return new Pair(Razryad.apply(Op.DIVREM, value, other.value));
    }
    public Pair sqrtRem() {
        return new Pair(Razryad.apply(Op.SQRTREM, value, null));
    }
    public Pair rootRem(int k) {
        return new Pair(Razryad.apply(Op.ROOTREM, value, Integer.toString(k)));
    }
}
