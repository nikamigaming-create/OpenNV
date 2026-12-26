using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Tools;

/// <summary>Finds out where in a mission somebody could stand and in which direction there is most to see.</summary>
internal sealed class TacticsGridSight
{
    private const float Unit = TacticsPoint.Metres;
    // How much room somebody needs above a floor, in units.
    private const int Room = 8;
    private const int Ways = 16;

    private readonly Dictionary<(int X, int Z), List<(int From, int To)>> _full = [];

    internal TacticsGridSight(TacticsMap map)
    {
        foreach (var placed in map.Placements)
        {
            if (placed.Traits.HasFlag(TacticsTraits.Invisible)) continue;
            for (var x = placed.From.X; x < placed.To.X; x++)
                for (var z = placed.From.Z; z < placed.To.Z; z++)
                {
                    if (!_full.TryGetValue((x, z), out var column)) _full[(x, z)] = column = [];
                    column.Add((placed.From.Y, placed.To.Y));
                }
        }
        foreach (var column in _full.Values) column.Sort();
    }

    /// <summary>All sectors with something in them.</summary>
    internal IEnumerable<Vector2I> Sectors(float side) =>
        _full.Keys.Select(at => new Vector2I((int)(at.X * Unit / side), (int)(at.Z * Unit / side))).Distinct().OrderBy(sector => sector.Y).ThenBy(sector => sector.X);

    /// <summary>The lowest place somebody could stand on near a spot. North is counted up, as the game does.</summary>
    internal Vector3 Ground(Vector2 at) => new(at.X, (Floor((int)(at.X / Unit), (int)(at.Y / Unit)) ?? 0) * Unit, -at.Y);

    /// <summary>The place in a part of the mission from which one sees farthest, with the direction. The eye is that high above the ground.</summary>
    internal (Vector3 Eye, Vector3 Way) Best(Rect2 part, float eye)
    {
        const int Tries = 7;
        var best = (Seen: -1f, Eye: Ground(part.GetCenter()) + Vector3.Up * eye, Way: Vector3.Forward);
        for (var column = 0; column < Tries; column++)
            for (var row = 0; row < Tries; row++)
            {
                var at = part.Position + part.Size * new Vector2((column + .5f) / Tries, (row + .5f) / Tries);
                if (Floor((int)(at.X / Unit), (int)(at.Y / Unit)) is not { } floor) continue;
                var from = new Vector3(at.X, floor * Unit + eye, -at.Y);
                for (var turn = 0; turn < Ways; turn++)
                {
                    var way = Vector3.Forward.Rotated(Vector3.Up, Mathf.Tau * turn / Ways);
                    // A view of the sector itself is worth more than one out of it.
                    var inward = (part.GetCenter() - at).Normalized().Dot(new(way.X, -way.Z));
                    var seen = Math.Min(Free(from, way), 14) + inward * 6;
                    if (seen > best.Seen) best = (seen, from, way);
                }
            }
        return (best.Eye, best.Way);
    }

    private int? Floor(int x, int z)
    {
        if (!_full.TryGetValue((x, z), out var column)) return null;
        for (var one = 0; one < column.Count; one++)
        {
            var top = column[one].To;
            if (!column.Exists(other => other.From < top + Room && other.To > top)) return top;
        }
        return null;
    }

    /// <summary>How far one sees before something stands in the way.</summary>
    private float Free(Vector3 from, Vector3 way)
    {
        const float Farthest = 14, Step = .25f;
        for (var far = Step; far < Farthest; far += Step)
        {
            var at = from + way * far;
            var (x, y, z) = (Mathf.FloorToInt(at.X / Unit), Mathf.FloorToInt(at.Y / Unit), Mathf.FloorToInt(-at.Z / Unit));
            if (_full.TryGetValue((x, z), out var column) && column.Exists(full => full.From <= y && y < full.To)) return far;
        }
        return Farthest;
    }
}
