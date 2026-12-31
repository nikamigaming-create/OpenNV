using System.Diagnostics;
using Godot;

namespace OpenNV.Runtime.Presentation.Rendering;

// All ordinary world upload owners spend the same allowance. Native operations
// are indivisible: record their actual cost, including an overrun, before any
// other owner admits work. This is admission control, not a hard GPU deadline.
internal static class NativePublicationBudget
{
    private static ulong _frame = ulong.MaxValue;
    private static double _spent;
    private static bool _nearPending, _distantPending;
    private static bool _priorityStarted;
    private static LoadingPace _pace = new();
    private static long _began;

    internal static void SetPending(bool distant, bool pending)
    {
        if (distant) _distantPending = pending; else _nearPending = pending;
    }
    // A flying eye crosses land much faster than a player walks, and nothing it does waits on input.
    private static double Most => Loading || FreeFlight.Settling ? 40 : FreeFlight.Active ? Filming ? 80 : 9 : 2;
    // Behind a loading screen or a curtain no picture can be late.
    internal static double Milliseconds => Loading || FreeFlight.Settling || Filming ? Most : Most * _pace.Share;
    /// <summary>The loading screen is up: nothing on it waits for a frame.</summary>
    internal static bool Loading { get; set; }
    // A film written frame by frame has no clock to keep up with.
    private static readonly bool Filming = OS.HasFeature("movie");

    internal static bool TryBegin(bool distant, out long started)
    {
        var frame = Engine.GetProcessFrames();
        started = _admitted = Stopwatch.GetTimestamp();
        if (_frame != frame)
        {
            if (_frame + 1 == frame && !Loading && !FreeFlight.Settling) _pace.Picture(Stopwatch.GetElapsedTime(_began, started).TotalMilliseconds);
            (_frame, _began, _spent, _priorityStarted) = (frame, started, 0, false);
        }
        // Alternate first admission when both streams are active, so a slow
        // near operation cannot indefinitely starve distant refinement.
        var priorityDistant = (frame & 1) != 0;
        if (_nearPending && _distantPending && distant != priorityDistant && !_priorityStarted) return false;
        if (_spent >= Milliseconds) return false;
        if (distant == priorityDistant) _priorityStarted = true;
        return true;
    }

    /// <summary>Whether the operation admitted last may go on with its next step in the same frame.</summary>
    internal static bool Room => _spent + Stopwatch.GetElapsedTime(_admitted).TotalMilliseconds < Milliseconds;
    private static long _admitted;

    internal static double Complete(long started)
    {
        var elapsed = Stopwatch.GetElapsedTime(started).TotalMilliseconds;
        _spent += elapsed;
        return elapsed;
    }
}
