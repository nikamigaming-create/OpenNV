using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using Godot;
using OpenNV.Runtime.Diagnostics;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// The processor time the main thread spends on each picture. Unlike the clock on the wall it leaves out the time in which other programs had
/// the processor. It is told apart what went into moving bodies, into the game and into handing the picture to the card. It also counts what the
/// thread allocates and how long garbage collection stops the game.
/// </summary>
internal sealed class ThreadWork : IDisposable
{
    private readonly record struct Picture(double Physics, double Game, double Drawing, double Tidying, double[] Owners)
    {
        internal double Whole => Physics + Game + Drawing;
    }

    private readonly SceneTree _tree;
    private readonly double _cyclesPerMillisecond = MeasureCycleRate();
    private readonly List<Picture> _pictures = [];
    private Picture _picture;
    private Func<Picture, double, Picture> _doing = Game;
    private double[] _ownersBefore = [];
    private ulong _lastCycles;
    private long _allocatedAtStart;
    private TimeSpan _pausedAtStart, _pausedBefore;

    /// <summary>Has to be made at the start of a picture's game code, which is also where <see cref="EndPicture"/> belongs.</summary>
    internal ThreadWork(SceneTree tree)
    {
        _tree = tree;
        _tree.PhysicsFrame += BeginPhysics;
        RenderingServer.FramePreDraw += BeginDrawing;
        Restart();
    }

    public void Dispose()
    {
        _tree.PhysicsFrame -= BeginPhysics;
        RenderingServer.FramePreDraw -= BeginDrawing;
    }

    private static Picture Physics(Picture picture, double spent) => picture with { Physics = picture.Physics + spent };
    private static Picture Game(Picture picture, double spent) => picture with { Game = picture.Game + spent };
    private static Picture Drawing(Picture picture, double spent) => picture with { Drawing = picture.Drawing + spent };

    private void BeginPhysics() => Turn(Physics);
    private void BeginDrawing() => Turn(Drawing);

    /// <summary>Puts down the time since the last turn to what was being done, and goes on with something else.</summary>
    private void Turn(Func<Picture, double, Picture> to)
    {
        var cycles = ReadCycles();
        _picture = _doing(_picture, (cycles - _lastCycles) / _cyclesPerMillisecond);
        (_lastCycles, _doing) = (cycles, to);
    }

    internal void Restart()
    {
        _pictures.Clear();
        _allocatedAtStart = GC.GetAllocatedBytesForCurrentThread();
        _pausedAtStart = GC.GetTotalPauseDuration();
        Skip();
    }

    /// <summary>Leaves out what has gone by since the last picture.</summary>
    internal void Skip()
    {
        _picture = default;
        _doing = Game;
        _pausedBefore = GC.GetTotalPauseDuration();
        _ownersBefore = RuntimeFrameWork.Spent();
        _lastCycles = ReadCycles();
    }

    internal void EndPicture()
    {
        Turn(Game);
        var paused = GC.GetTotalPauseDuration();
        var owners = RuntimeFrameWork.Spent();
        _pictures.Add(_picture with { Tidying = (paused - _pausedBefore).TotalMilliseconds, Owners = [.. owners.Zip(_ownersBefore, (now, before) => now - before)] });
        (_picture, _pausedBefore, _ownersBefore) = (default, paused, owners);
    }

    public override string ToString()
    {
        if (_pictures.Count == 0) return "work=none";
        var sorted = _pictures.Select(picture => picture.Whole).Order().ToArray();
        var worst = _pictures.OrderByDescending(picture => picture.Whole).Take(1 + _pictures.Count / 100).ToArray();
        double Quantile(double part) => sorted[(int)(part * (sorted.Length - 1))];
        int Above(double limit) => sorted.Count(milliseconds => milliseconds > limit);
        var allocated = (GC.GetAllocatedBytesForCurrentThread() - _allocatedAtStart) / 1024.0 / sorted.Length;
        var paused = (GC.GetTotalPauseDuration() - _pausedAtStart).TotalMilliseconds;
        return string.Create(CultureInfo.InvariantCulture,
            $"work={sorted.Average():f1}ms median={Quantile(.5):f1} under99%={Quantile(.99):f1} worst1%={worst.Average(picture => picture.Whole):f1} most={sorted[^1]:f0} " +
            $"over16={Above(16.7)} over33={Above(33.3)} over100={Above(100)} of={sorted.Length} " +
            $"allocatedKB={allocated:f0} gcPauseMs={paused:f0} each=({Parts(_pictures)}) worst=({Parts(worst)}) worstOwners=({Owners(worst)})");

        string Parts(IReadOnlyCollection<Picture> of) => string.Create(CultureInfo.InvariantCulture,
            $"physics {of.Average(picture => picture.Physics):f1} game {of.Average(picture => picture.Game):f1} drawing {of.Average(picture => picture.Drawing):f1} stood-still-for-memory {of.Average(picture => picture.Tidying):f1}");
    }

    // Who took longest within the longest pictures, and how long at the most.
    private static string Owners(Picture[] pictures) => string.Join(' ', Enum.GetValues<RuntimeFrameWork.Owner>()
        .Select(owner => (owner, spent: Array.ConvertAll(pictures, picture => picture.Owners[(int)owner])))
        .OrderByDescending(one => one.spent.Sum()).Take(12)
        .Select(one => string.Create(CultureInfo.InvariantCulture, $"{one.owner}={one.spent.Average():f1}/{one.spent.Max():f0}")));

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
