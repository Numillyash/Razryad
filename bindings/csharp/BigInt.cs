using System;
using System.Globalization;

namespace Razryad;

/// <summary>Immutable value; native handles never survive a call.</summary>
public sealed class BigInt : IComparable<BigInt>, IEquatable<BigInt> {
    private readonly string value;

    public BigInt(long x) => value = x.ToString(CultureInfo.InvariantCulture);
    public BigInt(string text) {
        ArgumentNullException.ThrowIfNull(text);
        int start = text.StartsWith("-", StringComparison.Ordinal) ? 1 : 0;
        if (start == text.Length) throw new FormatException("Missing digits");
        for (int j = start; j < text.Length; j++)
            if (!char.IsAsciiDigit(text[j])) throw new FormatException("Expected ASCII digits");
        int i = start;
        while (i < text.Length && text[i] == '0') i++;
        value = i == text.Length ? "0" : (start == 1 ? "-" : "") + text[i..];
    }

    public override string ToString() => value;
    public override int GetHashCode() => value.GetHashCode();
    public override bool Equals(object? obj) => obj is BigInt x && Equals(x);
    public bool Equals(BigInt? other) => value == other?.value;
    public int CompareTo(BigInt? other) => other is null ? 1 :
        int.Parse(Integers.Apply(Op.Cmp, value, other.value)[0], CultureInfo.InvariantCulture);
    private static string Text(BigInt other) =>
        other?.value ?? throw new ArgumentNullException(nameof(other));
    private BigInt One(Op op, string? b = null) => new(Integers.Apply(op, value, b)[0]);
    private (BigInt First, BigInt Second) Pair(Op op, string? b = null) {
        var parts = Integers.Apply(op, value, b);
        return (new(parts[0]), new(parts[1]));
    }

    public BigInt Add(BigInt other) => One(Op.Add, Text(other));
    public BigInt Subtract(BigInt other) => One(Op.Sub, Text(other));
    public BigInt Multiply(BigInt other) => One(Op.Mul, Text(other));
    public BigInt Gcd(BigInt other) => One(Op.Gcd, Text(other));
    public BigInt Lcm(BigInt other) => One(Op.Lcm, Text(other));
    public BigInt And(BigInt other) => One(Op.And, Text(other));
    public BigInt Or(BigInt other) => One(Op.Or, Text(other));
    public BigInt Xor(BigInt other) => One(Op.Xor, Text(other));
    public BigInt Negate() => One(Op.Neg);
    public BigInt Not() => One(Op.Not);
    public BigInt Square() => One(Op.Square);
    public BigInt Factorial() => One(Op.Factorial);
    public BigInt Fibonacci() => One(Op.Fib);
    public BigInt ShiftLeft(int k) => One(Op.Shl, k.ToString(CultureInfo.InvariantCulture));
    public BigInt ShiftRight(int k) => One(Op.Shr, k.ToString(CultureInfo.InvariantCulture));
    public BigInt Pow(int k) => One(Op.Pow, k.ToString(CultureInfo.InvariantCulture));
    public BigInt Binomial(int k) => One(Op.Binom, k.ToString(CultureInfo.InvariantCulture));
    public (BigInt First, BigInt Second) DivRem(BigInt other) => Pair(Op.DivRem, Text(other));
    public (BigInt First, BigInt Second) SqrtRem() => Pair(Op.SqrtRem);
    public (BigInt First, BigInt Second) RootRem(int k) => Pair(Op.RootRem, k.ToString(CultureInfo.InvariantCulture));

    public static bool operator ==(BigInt? a, BigInt? b) => Equals(a, b);
    public static bool operator !=(BigInt? a, BigInt? b) => !Equals(a, b);
    public static bool operator <(BigInt a, BigInt b) => a.CompareTo(b) < 0;
    public static bool operator >(BigInt a, BigInt b) => a.CompareTo(b) > 0;
    public static bool operator <=(BigInt a, BigInt b) => a.CompareTo(b) <= 0;
    public static bool operator >=(BigInt a, BigInt b) => a.CompareTo(b) >= 0;
    public static BigInt operator +(BigInt a, BigInt b) => a.Add(b);
    public static BigInt operator -(BigInt a, BigInt b) => a.Subtract(b);
    public static BigInt operator *(BigInt a, BigInt b) => a.Multiply(b);
    public static BigInt operator &(BigInt a, BigInt b) => a.And(b);
    public static BigInt operator |(BigInt a, BigInt b) => a.Or(b);
    public static BigInt operator ^(BigInt a, BigInt b) => a.Xor(b);
    public static BigInt operator -(BigInt a) => a.Negate();
    public static BigInt operator ~(BigInt a) => a.Not();
    public static BigInt operator <<(BigInt a, int k) => a.ShiftLeft(k);
    public static BigInt operator >>(BigInt a, int k) => a.ShiftRight(k);
    // Both operators use Euclidean division, including negative dividends.
    public static BigInt operator /(BigInt a, BigInt b) => a.DivRem(b).First;
    public static BigInt operator %(BigInt a, BigInt b) => a.DivRem(b).Second;
}
