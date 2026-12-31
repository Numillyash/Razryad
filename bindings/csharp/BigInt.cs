using System;
using System.Globalization;
using System.Runtime.InteropServices;

namespace Razryad;

/// <summary>Immutable native integer. Dispose promptly in hot loops.</summary>
public sealed class BigInt : IComparable<BigInt>, IEquatable<BigInt>, IDisposable {
    private sealed class Owner : SafeHandle {
        internal Owner() : base(IntPtr.Zero, true) {}
        public override bool IsInvalid => handle == IntPtr.Zero;
        internal void Adopt(IntPtr ptr) => SetHandle(ptr);
        protected override bool ReleaseHandle() {
            Integers.Release(handle);
            return true;
        }
    }

    private readonly Owner owner = new();
    private BigInt() {}
    public BigInt(long x) : this(x.ToString(CultureInfo.InvariantCulture)) {}
    public BigInt(string text) {
        ArgumentNullException.ThrowIfNull(text);
        int start = text.StartsWith("-", StringComparison.Ordinal) ? 1 : 0;
        if (start == text.Length) throw new FormatException("Missing digits");
        for (int j = start; j < text.Length; j++)
            if (!char.IsAsciiDigit(text[j])) throw new FormatException("Expected ASCII digits");
        owner.Adopt(Integers.Read(text));
    }
    public static BigInt FromBytes(byte[] data) {
        ArgumentNullException.ThrowIfNull(data);
        var result = new BigInt();
        var status = Integers.FromBytes(data, (nuint)data.Length, out var ptr);
        if (status == 1) throw new FormatException("Invalid Razryad binary integer");
        Integers.Check(status);
        result.owner.Adopt(ptr);
        return result;
    }
    public byte[] ToBytes() {
        Integers.Check(Integers.ToBytes(owner, null, 0, out var size));
        var data = new byte[checked((int)size)];
        Integers.Check(Integers.ToBytes(owner, data, size, out _));
        return data;
    }
    private static uint Mode(bool littleEndian, bool signed) =>
        (littleEndian ? 1u : 0u) | (signed ? 2u : 0u);

    public static BigInt FromRaw(byte[] data, bool littleEndian=false, bool signed=false) =>
        Decode(data, Mode(littleEndian, signed));
    public static BigInt FromHex(string text) => Decode(System.Text.Encoding.ASCII.GetBytes(text), 4);
    public string ToHex() => System.Text.Encoding.ASCII.GetString(Encode(4, 0));
    public byte[] ToRaw(int width=0, bool littleEndian=false, bool signed=false) =>
        Encode(Mode(littleEndian, signed), width);

    private static BigInt Decode(byte[] data, uint mode) {
        ArgumentNullException.ThrowIfNull(data);
        var result = new BigInt();
        var status = Integers.Decode(mode, data, (nuint)data.Length, out var ptr);
        if (status == 1) throw new FormatException("Invalid integer encoding");
        Integers.Check(status);
        result.owner.Adopt(ptr);
        return result;
    }
    private byte[] Encode(uint mode, int width) {
        ArgumentOutOfRangeException.ThrowIfNegative(width);
        int status = Integers.Encode(owner, mode, (nuint)width, null, 0, out var size);
        if (status == 2) throw new OverflowException("Integer does not fit encoding");
        Integers.Check(status);
        var data = new byte[checked((int)size)];
        Integers.Check(Integers.Encode(owner, mode, (nuint)width, data, size, out _));
        return data;
    }
    public void Dispose() => owner.Dispose();

    // Pin both inputs for the complete call, even if Dispose races with it.
    private void Apply(Op op, BigInt? other, BigInt first, BigInt? second) {
        bool held = false, rhs = false;
        try {
            owner.DangerousAddRef(ref held);
            other?.owner.DangerousAddRef(ref rhs);
            IntPtr a = owner.DangerousGetHandle();
            IntPtr b = other?.owner.DangerousGetHandle() ?? IntPtr.Zero;
            if (second is null) {
                Integers.Check(Integers.Eval(op, a, b, out var p, IntPtr.Zero));
                first.owner.Adopt(p);
            } else {
                Integers.Check(Integers.Pair(op, a, b, out var p, out var q));
                first.owner.Adopt(p);
                second.owner.Adopt(q);
            }
        } finally {
            if (rhs) other!.owner.DangerousRelease();
            if (held) owner.DangerousRelease();
        }
    }

    public override string ToString() {
        bool held = false;
        try {
            owner.DangerousAddRef(ref held);
            return Integers.Decimal(owner.DangerousGetHandle());
        } finally {
            if (held) owner.DangerousRelease();
        }
    }
    public override int GetHashCode() => ToString().GetHashCode();
    public override bool Equals(object? obj) => obj is BigInt x && Equals(x);
    public bool Equals(BigInt? other) => ReferenceEquals(this, other) ||
        (other is not null && CompareTo(other) == 0);
    public int CompareTo(BigInt? other) {
        if (other is null) return 1;
        using var cmp = One(Op.Cmp, other);
        return int.Parse(cmp.ToString(), CultureInfo.InvariantCulture);
    }
    private static BigInt Required(BigInt x) => x ?? throw new ArgumentNullException(nameof(x));
    private BigInt One(Op op, BigInt? b = null) {
        var result = new BigInt();
        Apply(op, b, result, null);
        return result;
    }
    private BigInt Indexed(Op op, int k) {
        using var index = new BigInt(k);
        return One(op, index);
    }
    private (BigInt First, BigInt Second) Pair(Op op, BigInt? b = null) {
        var first = new BigInt();
        var second = new BigInt();
        Apply(op, b, first, second);
        return (first, second);
    }

    public BigInt Add(BigInt other) => One(Op.Add, Required(other));
    public BigInt Subtract(BigInt other) => One(Op.Sub, Required(other));
    public BigInt Multiply(BigInt other) => One(Op.Mul, Required(other));
    public BigInt Gcd(BigInt other) => One(Op.Gcd, Required(other));
    public BigInt Lcm(BigInt other) => One(Op.Lcm, Required(other));
    public BigInt And(BigInt other) => One(Op.And, Required(other));
    public BigInt Or(BigInt other) => One(Op.Or, Required(other));
    public BigInt Xor(BigInt other) => One(Op.Xor, Required(other));
    public BigInt Negate() => One(Op.Neg);
    public BigInt Not() => One(Op.Not);
    public BigInt Square() => One(Op.Square);
    public BigInt Factorial() => One(Op.Factorial);
    public BigInt Fibonacci() => One(Op.Fib);
    public BigInt ShiftLeft(int k) => Indexed(Op.Shl, k);
    public BigInt ShiftRight(int k) => Indexed(Op.Shr, k);
    public BigInt Pow(int k) => Indexed(Op.Pow, k);
    public BigInt Binomial(int k) => Indexed(Op.Binom, k);
    public (BigInt First, BigInt Second) DivRem(BigInt other) => Pair(Op.DivRem, Required(other));
    public (BigInt First, BigInt Second) SqrtRem() => Pair(Op.SqrtRem);
    public (BigInt First, BigInt Second) RootRem(int k) {
        using var index = new BigInt(k);
        return Pair(Op.RootRem, index);
    }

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
