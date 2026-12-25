using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// The processor time the main thread spends on each picture. Unlike the clock on the wall it leaves out the time in which other programs had
/// the processor. It also counts what the thread allocates and how long garbage collection stops the game.
/// </summary>
internal sealed class ThreadWork
{
    private readonly double _cyclesPerMillisecond = MeasureCycleRate();
    private readonly List<double> _milliseconds = [];
    private ulong _lastCycles;
    private long _allocatedAtStart;
    private TimeSpan _pausedAtStart;

    internal ThreadWork() => Restart();

    internal void Restart()
    {
        _milliseconds.Clear();
        _allocatedAtStart = GC.GetAllocatedBytesForCurrentThread();
        _pausedAtStart = GC.GetTotalPauseDuration();
        _lastCycles = ReadCycles();
    }

    internal void EndPicture()
    {
        var cycles = ReadCycles();
        _milliseconds.Add((cycles - _lastCycles) / _cyclesPerMillisecond);
        _lastCycles = cycles;
    }

    public override string ToString()
    {
        if (_milliseconds.Count == 0) return "work=none";
        var sorted = _milliseconds.Order().ToArray();
        double Quantile(double part) => sorted[(int)(part * (sorted.Length - 1))];
        int Above(double limit) => sorted.Count(milliseconds => milliseconds > limit);
        var allocated = (GC.GetAllocatedBytesForCurrentThread() - _allocatedAtStart) / 1024.0 / sorted.Length;
        var paused = (GC.GetTotalPauseDuration() - _pausedAtStart).TotalMilliseconds;
        return string.Create(CultureInfo.InvariantCulture,
            $"work={sorted.Average():f1}ms median={Quantile(.5):f1} worst1%={Quantile(.99):f1} most={sorted[^1]:f0} " +
            $"over16={Above(16.7)} over33={Above(33.3)} over100={Above(100)} of={sorted.Length} " +
            $"allocatedKB={allocated:f0} gcPauseMs={paused:f0}");
    }

    // The counter runs at one fixed rate. Of a few short spins the fastest is the one nobody interrupted.
    private static double MeasureCycleRate()
    {
        double fastest = 0;
        for (var attempt = 0; attempt < 5; attempt++)
        {
            var cycles = ReadCycles();
            var started = Stopwatch.GetTimestamp();
            while (Stopwatch.GetElapsedTime(started).TotalMilliseconds < 4) { }
            fastest = Math.Max(fastest, (ReadCycles() - cycles) / Stopwatch.GetElapsedTime(started).TotalMilliseconds);
        }
        return fastest;
    }

    private static ulong ReadCycles() => QueryThreadCycleTime(GetCurrentThread(), out var cycles) ? cycles :
        throw new InvalidOperationException("The thread's cycle count is unavailable.");

    [DllImport("kernel32.dll")]
    private static extern IntPtr GetCurrentThread();

    [DllImport("kernel32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool QueryThreadCycleTime(IntPtr thread, out ulong cycles);
}
