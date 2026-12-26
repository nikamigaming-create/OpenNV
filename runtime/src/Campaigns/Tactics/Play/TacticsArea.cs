using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A part of a mission that has a name.</summary>
internal sealed record TacticsArea(string Name, TacticsSpot From, TacticsSpot To)
{
    // Whoever stands on the floor of a zone is in it, though the floor may lie a little lower.
    private const float Slack = 2;

    internal TacticsSpot Middle => ((From + To) * .5f) with { Y = From.Y };

    /// <summary>How far its nearest side is from the middle, in metres.</summary>
    internal float Reach => Math.Min(To.X - From.X, To.Z - From.Z) * TacticsPoint.Metres / 2;

    internal bool Contains(TacticsSpot spot) =>
        spot.X >= From.X && spot.X <= To.X && spot.Z >= From.Z && spot.Z <= To.Z && spot.Y >= From.Y - Slack && spot.Y <= To.Y + Slack;

    internal static TacticsArea Of(TacticsZone zone)
    {
        var (one, other) = (Spot(zone.From), Spot(zone.To));
        return new(zone.Name, new(Math.Min(one.X, other.X), Math.Min(one.Y, other.Y), Math.Min(one.Z, other.Z)), new(Math.Max(one.X, other.X), Math.Max(one.Y, other.Y), Math.Max(one.Z, other.Z)));
    }

    private static TacticsSpot Spot(TacticsTriple metres) => TacticsSpot.OfMetres((metres.X, metres.Y, metres.Z));
}
