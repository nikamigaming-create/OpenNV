using Godot;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Measures in every frame how near to the eye full things give way to their stand-ins. While somebody travels that distance has to hold still:
/// whenever it shrinks and grows again, a ring is seen to breathe around them.
/// </summary>
internal sealed class RingWatch
{
    private float _least = float.PositiveInfinity, _most;
    private int _frames, _moved;
    private float _last = float.NaN;

    internal void Look()
    {
        var now = NativeExteriorDetailBlend.NearestChange;
        _frames++;
        if (Math.Abs(now - _last) > .05f) _moved++;
        (_least, _most, _last) = (Math.Min(_least, now), Math.Max(_most, now), now);
    }

    internal void Report(string name) => GD.Print($"OPENNV_RING_WATCH {name} frames={_frames} moved={_moved} nearest={_least:f1} farthest={_most:f1}");
}
