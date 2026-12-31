using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>One thing that stands in a mission: which model, on what spot, and in how large a box.</summary>
/// <param name="Turn">In degrees, for what is painted from behind or was turned by nature.</param>
/// <param name="Size">How much larger than usual it is.</param>
internal readonly record struct TacticsStandingThing(string Model, TacticsThingRow Row, Vector3 Foot, Vector3 Box, bool LooksLeft, float Turn, float Size, TacticsPlacement? Origin = null);

/// <summary>Gathers everything in a mission that is a model, and what goes on growing around it.</summary>
internal sealed partial class TacticsStanding
{
    private readonly Dictionary<string, (bool LooksLeft, bool LooksAway)> _ways = [];
    private readonly Dictionary<TacticsGrowth, TacticsThingRow> _growths = [];

    internal List<TacticsStandingThing> Things { get; } = [];

    internal void Add(TacticsPlacement placed, string tile, TacticsThingRow row)
    {
        var (from, to) = (placed.From, placed.To);
        var foot = TacticsWorldShape.Metres((from.X + to.X) / 2f, from.Y, (from.Z + to.Z) / 2f);
        var box = new Vector3(to.X - from.X, to.Y - from.Y, to.Z - from.Z) * TacticsPoint.Metres;
        var model = row.Models[(int)(Chance(from, 1) * row.Models.Length) % row.Models.Length];
        var (looksLeft, looksAway) = WayOf(tile);
        var turn = row.Loose ? Chance(from, 2) * 360 : looksAway ? 180 : 0;
        Things.Add(new(model, row, foot, box, looksLeft, turn, row.Loose ? Mathf.Lerp(.82f, 1.22f, Chance(from, 3)) : 1, placed));
    }

    /// <summary>Lets something grow on a piece of ground.</summary>
    internal void Grow(TacticsPlacement placed, TacticsGrowth growth)
    {
        if (!_growths.TryGetValue(growth, out var row)) _growths[growth] = row = new([], growth.Models, Loose: true, Plant: true);
        var (from, size) = (placed.From, placed.To - placed.From);
        var many = (int)(growth.Each + Chance(from, 4));
        for (var one = 0; one < many; one++)
        {
            var (x, z) = (from.X + Chance(from, 10 + one) * size.X, from.Z + Chance(from, 40 + one) * size.Z);
            var model = growth.Models[(int)(Chance(from, 70 + one) * growth.Models.Length) % growth.Models.Length];
            Things.Add(new(model, row, TacticsWorldShape.Metres(x, placed.To.Y, z), Vector3.One, false, Chance(from, 100 + one) * 360, Mathf.Lerp(.7f, 1.3f, Chance(from, 130 + one))));
        }
    }

    /// <summary>Lets everything stand on the land as it has become.</summary>
    internal void Settle(TacticsLand land)
    {
        for (var one = 0; one < Things.Count; one++)
            if (land.Height(Things[one].Foot) is { } height) Things[one] = Things[one] with { Foot = Things[one].Foot with { Y = height } };
    }

    /// <summary>
    /// Plants go on around the mission as they grow within it: each edge is a mirror, and the farther from it, the fewer stand there.
    /// </summary>
    internal void GrowBeyond(TacticsBeyond beyond, Aabb mission)
    {
        const float Reach = 90;
        var plants = Things.Where(thing => thing.Row.Plant).ToArray();
        foreach (var plant in plants)
            for (var east = -1; east <= 1; east++)
                for (var south = -1; south <= 1; south++)
                {
                    if (east == 0 && south == 0) continue;
                    var at = new Vector2(Mirrored(plant.Foot.X, mission.Position.X, mission.End.X, east), Mirrored(plant.Foot.Z, mission.Position.Z, mission.End.Z, south));
                    var far = new Vector2(Math.Max(mission.Position.X - at.X, at.X - mission.End.X), Math.Max(mission.Position.Z - at.Y, at.Y - mission.End.Z)).Clamp(Vector2.Zero, Vector2.Inf).Length();
                    var (column, row) = ((int)(at.X * 8), (int)(at.Y * 8));
                    if (TacticsRoughness.Chance(column, row, 5) < far / Reach) continue;
                    var turn = TacticsRoughness.Chance(column, row, 6) * 360;
                    Things.Add(plant with { Foot = new(at.X, beyond.Height(at), at.Y), Turn = plant.Row.Loose ? turn : plant.Turn });
                }
    }

    private static float Mirrored(float at, float least, float most, int side) => side switch
    {
        < 0 => 2 * least - at,
        > 0 => 2 * most - at,
        _ => at,
    };

    private static float Chance(TacticsPoint at, int seed) => TacticsRoughness.Chance(at.X, at.Y, at.Z, seed);

    /// <summary>A thing was painted once for each way it can stand, and the name of the tile ends in that way.</summary>
    private (bool LooksLeft, bool LooksAway) WayOf(string tile)
    {
        if (_ways.TryGetValue(tile, out var known)) return known;
        var way = Way().Match(System.IO.Path.GetFileNameWithoutExtension(tile)).Groups[1].Value.ToUpperInvariant();
        return _ways[tile] = (way is "SW" or "NE", way.StartsWith('N'));
    }

    [GeneratedRegex("[_ ](NE|SE|SW|NW)(?![A-Za-z])", RegexOptions.IgnoreCase | RegexOptions.RightToLeft)]
    private static partial Regex Way();
}
