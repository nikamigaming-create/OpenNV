using System.Collections;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Which units of a mission are full, so that sides nobody can see are left out.</summary>
internal sealed class TacticsFilled(TacticsPoint size)
{
    private readonly BitArray _units = new(size.X * size.Y * size.Z);

    internal void Fill(int x, int y, int z)
    {
        if (Index(x, y, z) is { } unit) _units[unit] = true;
    }

    internal void Fill(TacticsPoint least, TacticsPoint most)
    {
        for (var y = least.Y; y < most.Y; y++)
            for (var z = least.Z; z < most.Z; z++)
                for (var x = least.X; x < most.X; x++) Fill(x, y, z);
    }

    /// <summary>Whether everything right behind one side of a box is full.</summary>
    /// <param name="out">Which way the side faces: one step along one axis.</param>
    internal bool Covers(TacticsPoint least, TacticsPoint most, TacticsPoint @out)
    {
        var (first, last) = (least, most);
        if (@out.X != 0) (first, last) = @out.X > 0 ? (least with { X = most.X }, most with { X = most.X + 1 }) : (least with { X = least.X - 1 }, most with { X = least.X });
        if (@out.Y != 0) (first, last) = @out.Y > 0 ? (least with { Y = most.Y }, most with { Y = most.Y + 1 }) : (least with { Y = least.Y - 1 }, most with { Y = least.Y });
        if (@out.Z != 0) (first, last) = @out.Z > 0 ? (least with { Z = most.Z }, most with { Z = most.Z + 1 }) : (least with { Z = least.Z - 1 }, most with { Z = least.Z });
        for (var y = first.Y; y < last.Y; y++)
            for (var z = first.Z; z < last.Z; z++)
                for (var x = first.X; x < last.X; x++)
                    if (Index(x, y, z) is not { } unit || !_units[unit]) return false;
        return true;
    }

    private int? Index(int x, int y, int z) =>
        x < 0 || y < 0 || z < 0 || x >= size.X || y >= size.Y || z >= size.Z ? null : (y * size.Z + z) * size.X + x;
}
