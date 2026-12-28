using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Campaigns.Tactics.Country;

/// <summary>A piece of the land that is kept level and free for something of our own. It is a square along the axes of the scene.</summary>
/// <param name="Dot">The dot of the world map its middle lies at.</param>
/// <param name="Side">How long it is, in metres.</param>
internal sealed record TacticsLot(string Name, Vector2I Dot, float Side)
{
    /// <summary>So many metres round it the ground goes over into the hills.</summary>
    internal const float Apron = 36;

    /// <summary>How far a spot lies outside of it, in metres.</summary>
    /// <param name="corner">The dot of the map at which the land begins that the spot is measured in.</param>
    internal float Distance(Vector2 ground, Vector2I corner) =>
        ((ground - ClassicCountryTerrain.Ground(Dot - corner)).Abs() - Vector2.One * (Side / 2)).Max(Vector2.Zero).Length();
}
