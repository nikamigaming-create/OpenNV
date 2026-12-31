using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Makes the skin of one pipe or beam.</summary>
/// <param name="origin">Where the box lies in which the rod is measured, in units.</param>
internal sealed class TacticsTube(TacticsRod rod, Vector3 origin, TacticsSheetPlace picture)
{
    private const int Round = 14, Square = 4;

    private readonly int _sides = rod.IsRound ? Round : Square;

    internal void Build(TacticsFabric fabric, int stuff)
    {
        var way = rod.Way;
        // The first direction across stays as it is all along, so a bend does not twist.
        var across = Across(way[1] - way[0], way[^1] - way[^2]);
        for (var part = 0; part + 1 < way.Length; part++)
            for (var side = 0; side < _sides; side++)
            {
                var (left, right) = (side / (float)_sides, (side + 1) / (float)_sides);
                var flat = Outward(part, (left + right) / 2, across);
                fabric.Square(At(part, left), At(part, right), At(part + 1, right), At(part + 1, left));

                int At(int corner, float turn) => Point(fabric, corner, turn, across, rod.IsRound ? Outward(corner, turn, across) : flat, stuff);
            }
        End(0, -Ahead(0));
        End(way.Length - 1, Ahead(way.Length - 1));

        void End(int corner, Vector3 normal)
        {
            for (var side = 1; side + 1 < _sides; side++)
            {
                var (one, other) = (side / (float)_sides, (side + 1) / (float)_sides);
                if (corner != 0) (one, other) = (other, one);
                fabric.Triangle(Point(fabric, corner, 0, across, normal, stuff), Point(fabric, corner, other, across, normal, stuff), Point(fabric, corner, one, across, normal, stuff));
            }
        }
    }

    private Vector3 Ahead(int corner)
    {
        var way = rod.Way;
        return (way[Math.Min(corner + 1, way.Length - 1)] - way[Math.Max(corner - 1, 0)]).Normalized();
    }

    /// <summary>A direction that is square to both ends.</summary>
    private static Vector3 Across(Vector3 first, Vector3 last)
    {
        var across = first.Cross(last);
        if (across.LengthSquared() > .0001f) return across.Normalized();
        var up = Math.Abs(first.Normalized().Y) > .9f ? Vector3.Right : Vector3.Up;
        return first.Cross(up).Normalized();
    }

    private Vector3 Outward(int corner, float turn, Vector3 across)
    {
        // A beam stands on a side and not on an edge.
        var angle = (turn + (rod.IsRound ? 0 : .125f)) * Mathf.Tau;
        return across * Mathf.Cos(angle) + Ahead(corner).Cross(across) * Mathf.Sin(angle);
    }

    private int Point(TacticsFabric fabric, int corner, float turn, Vector3 across, Vector3 normal, int stuff)
    {
        var reach = rod.Thick / 2 * (rod.IsRound ? 1 : Mathf.Sqrt2);
        var at = rod.Way[corner] + Outward(corner, turn, across) * reach;
        var place = origin + at;
        // In the engine south lies the other way.
        return fabric.Point(TacticsWorldShape.Metres(place.X, place.Y, place.Z), normal with { Z = -normal.Z }, picture.Dot(at), stuff);
    }
}
