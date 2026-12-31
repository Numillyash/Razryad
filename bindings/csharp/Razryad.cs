using System;
using System.Runtime.InteropServices;
using System.Text;

namespace Razryad;
public enum Op : uint { Add=1, Sub, Mul, DivRem, Gcd, Lcm, Cmp, Neg, Square,
    SqrtRem, Pow, RootRem, And, Or, Xor, Not, Shl, Shr, Factorial, Fib, Binom }

public static class Integers {
    private const string Lib = "razryad";
    static Integers() {
        var path = Environment.GetEnvironmentVariable("RAZRYAD_LIBRARY")
            ?? throw new InvalidOperationException("Set RAZRYAD_LIBRARY");
        var handle = NativeLibrary.Load(System.IO.Path.GetFullPath(path));
        NativeLibrary.SetDllImportResolver(typeof(Integers).Assembly,
            (name, _, _) => name == Lib ? handle : IntPtr.Zero);
        if (Version() != 1) throw new InvalidOperationException("ABI mismatch");
    }
    [DllImport(Lib, EntryPoint="razryad_v1_version", CallingConvention=CallingConvention.Cdecl)]
    private static extern uint Version();
    [DllImport(Lib, EntryPoint="razryad_v1_parse", CallingConvention=CallingConvention.Cdecl)]
    private static extern int Parse(byte[] data, nuint len, out IntPtr value);
    [DllImport(Lib, EntryPoint="razryad_v1_release", CallingConvention=CallingConvention.Cdecl)]
    internal static extern void Release(IntPtr value);
    [DllImport(Lib, EntryPoint="razryad_v1_format", CallingConvention=CallingConvention.Cdecl)]
    private static extern int Format(IntPtr value, [Out] byte[]? data, nuint cap, out nuint len);
    [DllImport(Lib, EntryPoint="razryad_v1_apply", CallingConvention=CallingConvention.Cdecl)]
    internal static extern int Eval(Op op, IntPtr a, IntPtr b, out IntPtr x, IntPtr second);
    [DllImport(Lib, EntryPoint="razryad_v1_apply", CallingConvention=CallingConvention.Cdecl)]
    internal static extern int Pair(Op op, IntPtr a, IntPtr b, out IntPtr x, out IntPtr y);

    [DllImport(Lib, EntryPoint="razryad_v1_from_bytes", CallingConvention=CallingConvention.Cdecl)]
    internal static extern int FromBytes(byte[] data, nuint len, out IntPtr value);
    [DllImport(Lib, EntryPoint="razryad_v1_to_bytes", CallingConvention=CallingConvention.Cdecl)]
    internal static extern int ToBytes(SafeHandle value, [Out] byte[]? data, nuint cap, out nuint len);

    [DllImport(Lib, EntryPoint="razryad_v1_decode", CallingConvention=CallingConvention.Cdecl)]
    internal static extern int Decode(uint mode, byte[] data, nuint len, out IntPtr value);
    [DllImport(Lib, EntryPoint="razryad_v1_encode", CallingConvention=CallingConvention.Cdecl)]
    internal static extern int Encode(SafeHandle value, uint mode, nuint width,
                                      [Out] byte[]? data, nuint cap, out nuint len);

    internal static void Check(int status) {
        if (status == 3) throw new DivideByZeroException();
        if (status != 0) throw new ArithmeticException($"Razryad status {status}");
    }
    internal static IntPtr Read(string text) {
        var bytes = Encoding.UTF8.GetBytes(text);
        Check(Parse(bytes, (nuint)bytes.Length, out var value));
        return value;
    }
    internal static string Decimal(IntPtr value) {
        Check(Format(value, null, 0, out var len));
        var bytes = new byte[checked((int)len)];
        Check(Format(value, bytes, len, out _));
        return Encoding.ASCII.GetString(bytes);
    }
    public static string[] Apply(Op op, string a, string? b = null) {
        IntPtr x = default, y = default, p = default, q = default;
        try {
            x = Read(a);
            if (b != null) y = Read(b);
            if (op is Op.DivRem or Op.SqrtRem or Op.RootRem) {
                Check(Pair(op, x, y, out p, out q));
                return new[] { Decimal(p), Decimal(q) };
            }
            Check(Eval(op, x, y, out p, IntPtr.Zero));
            return new[] { Decimal(p) };
        } finally {
            Release(q); Release(p); Release(y); Release(x);
        }
    }
}
