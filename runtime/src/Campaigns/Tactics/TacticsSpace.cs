using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>Between the units of the game, whose Z axis points the other way, and the metres in which a mission is shown.</summary>
internal static class TacticsSpace
{
    internal static Vector3 Metres(this TacticsSpot spot) => new Vector3(spot.X, spot.Y, -spot.Z) * TacticsPoint.Metres;

    internal static TacticsSpot Units(this Vector3 place) => new(place.X / TacticsPoint.Metres, place.Y / TacticsPoint.Metres, -place.Z / TacticsPoint.Metres);

    /// <summary>A direction, which has no length to turn into metres.</summary>
    internal static Vector3 Way(this TacticsSpot way) => new(way.X, way.Y, -way.Z);

    internal static TacticsSpot Way(this Vector3 way) => new(way.X, way.Y, -way.Z);
}
