using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Chance that always falls the same way at the same place, so that neighbours fit together.</summary>
internal static class TacticsRoughness
{
    /// <summary>A number from zero to one that belongs to a place on a grid.</summary>
    internal static float Chance(int x, int y, int z, int seed = 0)
    {
        unchecked
        {
            var mixed = (uint)(x * 73856093 ^ y * 19349663 ^ z * 83492791 ^ seed * 1640531527);
            mixed = (mixed ^ mixed >> 15) * 2246822519u;
            mixed = (mixed ^ mixed >> 13) * 3266489917u;
            return (mixed ^ mixed >> 16) / (float)uint.MaxValue;
        }
    }

    /// <summary>Goes smoothly between minus one and one. A wave is about as long as one unit of the place.</summary>
    internal static float Wave(Vector3 place, int seed = 0)
    {
        var corner = place.Floor();
        var within = place - corner;
        within = within * within * (3 * Vector3.One - 2 * within);
        var (x, y, z) = ((int)corner.X, (int)corner.Y, (int)corner.Z);
        float Along(int up, int back) => Mathf.Lerp(Chance(x, y + up, z + back, seed), Chance(x + 1, y + up, z + back, seed), within.X);
        float Level(int back) => Mathf.Lerp(Along(0, back), Along(1, back), within.Y);
        return Mathf.Lerp(Level(0), Level(1), within.Z) * 2 - 1;
    }

    /// <summary>Large waves with smaller ones on them.</summary>
    internal static float Waves(Vector3 place, int seed = 0) => Wave(place, seed) * .6f + Wave(place * 2.3f, seed + 1) * .28f + Wave(place * 5.1f, seed + 2) * .12f;
}
