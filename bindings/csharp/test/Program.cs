using Razryad;
using System;
if (string.Join(" ", Integers.Apply(Op.DivRem, "-7", "-3")) != "3 2" ||
    Integers.Apply(Op.Fib, "100")[0] != "354224848179261915075") throw new Exception();
try {
    Integers.Apply(Op.DivRem, "1", "0");
    throw new Exception();
} catch (DivideByZeroException) { Console.WriteLine("C# OK"); }
