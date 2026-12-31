using System;
using System.Diagnostics;
using Razryad;

int count = int.Parse(args[1]);
using var y = new BigInt(args[0]);
for (int j=0; j<12; ++j) {
    if (args[2]=="decimal") {
        var x = args[0];
        long start = Stopwatch.GetTimestamp();
        for (int i=0; i<count; ++i) x = Integers.Apply(Op.Add, x, args[0])[0];
        Console.WriteLine($"{Stopwatch.GetElapsedTime(start).Ticks * 100} {x}");
    } else {
        var x = new BigInt(args[0]);
        long start = Stopwatch.GetTimestamp();
        for (int i=0; i<count; ++i) {
            var next = x + y;
            x.Dispose();
            x = next;
        }
        Console.WriteLine($"{Stopwatch.GetElapsedTime(start).Ticks * 100} {x}");
        x.Dispose();
    }
}
