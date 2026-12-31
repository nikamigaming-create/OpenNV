using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Tools;

/// <summary>Finds out where in a mission somebody could stand and in which direction there is most to see.</summary>
internal sealed class TacticsGridSight
{
    private const float Unit = TacticsPoint.Metres;
    // How much room somebody needs above a floor, in units.
    private const int Room = 8;
    private const int Ways = 16;

    private readonly Dictionary<(int X, int Z), List<(int From, int To, bool Floor)>> _full = [];
    private readonly TacticsBoard _board;
    private readonly int _level;

    /// <summary>How high a floor must lie to count, in units: what is above a cellar is looked at from there on.</summary>
    internal int Least { get; set; } = int.MinValue;

    internal TacticsGridSight(TacticsMap map)
    {
        _board = new(map, []);
        _level = map.From.Y;
        foreach (var placed in map.Placements)
        {
            if (placed.Traits.HasFlag(TacticsTraits.Invisible)) continue;
            var tile = map.Shapes[placed.Tile];
            var floor = tile.Kind == TacticsTileKind.Floor && !tile.Traits.HasFlag(TacticsTraits.Nothing) &&
                !placed.Traits.HasFlag(TacticsTraits.Ethereal);
            for (var x = placed.From.X; x < placed.To.X; x++)
                for (var z = placed.From.Z; z < placed.To.Z; z++)
                {
                    if (!_full.TryGetValue((x, z), out var column)) _full[(x, z)] = column = [];
                    column.Add((placed.From.Y, placed.To.Y, floor));
                }
        }
        foreach (var column in _full.Values) column.Sort();
    }

    /// <summary>All sectors with something in them.</summary>
    internal IEnumerable<Vector2I> Sectors(float side) =>
        _full.Keys.Select(at => new Vector2I((int)(at.X * Unit / side), (int)(at.Z * Unit / side))).Distinct().OrderBy(sector => sector.Y).ThenBy(sector => sector.X);

    /// <summary>The lowest place somebody could stand on near a spot. North is counted up, as the game does.</summary>
    internal Vector3 Ground(Vector2 at)
    {
        var x = Mathf.RoundToInt(at.X / Unit);
        var z = Mathf.RoundToInt(at.Y / Unit);
        // Keep the cut at the room's floor even when the sector centre falls on a wall, crate or roof.
        if (_full.TryGetValue((x, z), out var column))
            foreach (var tile in column)
                if (tile.Floor && tile.To >= Least) return new(at.X, tile.To * Unit, -at.Y);
        return new(at.X, Math.Max(_level, Least) * Unit, -at.Y);
    }

    /// <summary>The place in a part of the mission from which one sees farthest, with the direction. The eye is that high above the ground.</summary>
    internal (Vector3 Eye, Vector3 Way, bool Stood) Best(Rect2 part, float eye)
    {
        const int Tries = 7;
        var middle = Ground(part.GetCenter());
        var best = (Seen: float.NegativeInfinity, Eye: middle + Vector3.Up * eye, Way: Vector3.Forward);
        for (var column = 0; column < Tries; column++)
            for (var row = 0; row < Tries; row++)
            {
                var at = part.Position + part.Size * new Vector2((column + .5f) / Tries, (row + .5f) / Tries);
                var x = Mathf.RoundToInt(at.X / Unit);
                var z = Mathf.RoundToInt(at.Y / Unit);
                if (Floor(x, z) is not { } floor) continue;
                var from = new Vector3(x * Unit, floor * Unit + eye, -z * Unit);
                for (var turn = 0; turn < Ways; turn++)
                {
                    var way = Vector3.Forward.Rotated(Vector3.Up, Mathf.Tau * turn / Ways);
                    // A view of the sector itself is worth more than one out of it.
                    var inward = (part.GetCenter() - at).Normalized().Dot(new(way.X, -way.Z));
                    var seen = Math.Min(Free(from, way), 14) + inward * 6 - 3 * Math.Abs(floor * Unit - middle.Y);
                    if (seen > best.Seen) best = (seen, from, way);
                }
            }
        return (best.Eye, best.Way, float.IsFinite(best.Seen));
    }

    private int? Floor(int x, int z)
    {
        if (!_full.TryGetValue((x, z), out var column)) return null;
        foreach (var tile in column)
            if (tile.Floor && tile.To >= Least && _board.TryStand(x, z, tile.To, Room, out var spot)) return spot.Y;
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
