using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Brings a hand to a place by bending the elbow and swinging the arm.</summary>
internal static class ClassicReach
{
    // An arm that is quite straight or folded up has no side to bend to.
    private const float Slack = .002f;

    /// <summary>How the upper arm and the forearm have to be turned about their joints, from how they stand now.</summary>
    internal static (Basis Upper, Basis Lower) Turns(Vector3 shoulder, Vector3 elbow, Vector3 hand, Vector3 target)
    {
        var (back, ahead) = (shoulder - elbow, hand - elbow);
        var (upper, lower) = (back.Length(), ahead.Length());
        var way = target - shoulder;
        var distance = Math.Clamp(way.Length(), MathF.Abs(upper - lower) + Slack, upper + lower - Slack);
        var wanted = MathF.Acos(Math.Clamp((upper * upper + lower * lower - distance * distance) / (2 * upper * lower), -1, 1));
        var hinge = back.Cross(ahead);
        hinge = hinge.LengthSquared() < 1e-8f ? Vector3.Right : hinge.Normalized();
        var bend = new Basis(hinge, wanted - back.AngleTo(ahead));
        var reached = bend * ahead - back;
        var swing = new Basis(new Quaternion(reached.Normalized(), way.Normalized()));
        return (swing, swing * bend);
    }
}
