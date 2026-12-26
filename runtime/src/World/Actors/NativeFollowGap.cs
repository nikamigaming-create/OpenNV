using Godot;

namespace OpenNV.Runtime.World.Actors;

/// <summary>
/// How closely somebody keeps behind the one they follow. They set off once that one is farther away than their orders say and go on until
/// they have caught up properly, so that they do not take a step for every step of the other.
/// </summary>
internal sealed class NativeFollowGap
{
    // Nobody can stand closer to another than this without pushing.
    private const float ElbowRoom = .9f;
    private const double StepBackSeconds = 4;
    private bool _catchingUp;
    private Vector3 _aside;
    private double _asideSeconds;

    /// <summary>Has them go to a spot out of the way first. They give it up when they do not get there soon.</summary>
    internal void StepBack(Vector3 spot)
    {
        _aside = spot;
        _asideSeconds = StepBackSeconds;
        _catchingUp = false;
    }

    /// <summary>The spot they are stepping back to, until they are there.</summary>
    internal Vector3? Aside(Vector3 own, double delta)
    {
        if (_asideSeconds <= 0) return null;
        _asideSeconds -= delta;
        if (own.DistanceTo(_aside) <= Beside * 1.5f) _asideSeconds = 0;
        return _asideSeconds > 0 ? _aside : null;
    }
    internal const float Beside = .3f;

    /// <summary>How near they must come before they stop, given how far apart the two are now.</summary>
    internal float Reach(float apart, float distance)
    {
        var close = MathF.Min(distance, MathF.Max(distance / 2, ElbowRoom));
        if (apart > distance) _catchingUp = true;
        else if (apart <= close) _catchingUp = false;
        return _catchingUp ? close : distance;
    }
}

/// <summary>Where those who come along with the player end up after a journey.</summary>
internal static class NativeFollowerArrival
{
    internal const float Nearest = 2, Farthest = 2.5f, Reach = 6;

    /// <summary>
    /// How good a spot is, less being better: beside or behind the player rather than in front, two to two and a half metres away.
    /// </summary>
    internal static float Rank(Vector3 offset, Vector3 forward)
    {
        var flat = new Vector2(offset.X, offset.Z);
        var away = flat.Length();
        if (away < .01f) return float.MaxValue;
        var off = away < Nearest ? (Nearest - away) * 2 : MathF.Max(0, away - Farthest);
        var ahead = flat.Dot(new Vector2(forward.X, forward.Z).Normalized()) / away;
        return off + MathF.Max(0, ahead) + MathF.Abs(offset.Y);
    }

    /// <summary>The spots around the player that are looked at first, the best of them to begin with.</summary>
    internal static IEnumerable<Vector3> Around(Vector3 forward) => new[] { 2.25f, 2.5f, 2, 3, 1.5f, 4 }.SelectMany(away => Enumerable.Range(0, 16)
        .Select(index => new Vector3(MathF.Cos(index * MathF.Tau / 16), 0, MathF.Sin(index * MathF.Tau / 16)) * away)).OrderBy(offset => Rank(offset, forward));
}
