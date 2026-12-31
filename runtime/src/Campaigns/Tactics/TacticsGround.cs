using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>An open side below the edge of higher ground, one cell wide.</summary>
/// <param name="Floor">The higher ground it belongs to.</param>
/// <param name="X">Where it begins. From there it goes on along the edge; seen from outside, from left to right.</param>
/// <param name="OutX">Which way it faces.</param>
internal readonly record struct TacticsBank(TacticsPlacement Floor, int X, int Z, int AlongX, int AlongZ, int OutX, int OutZ, int Top, int Bottom);

/// <summary>The floors of a mission, looked up by where they lie. All of them keep to a grid of cells.</summary>
internal sealed class TacticsGround
{
    internal const int Cell = 6;
    // Ground this little lower is a step, and the floor above is thick enough to close it.
    private const int Step = 2;
    // Banks stand that far under the edge, so that a painted cliff in front of them is what shows.
    private const int Inside = 1;
    // Land goes on beneath its roofs and hills and fills its whole space. The rooms of a bunker leave most of it empty.
    private const float ShareOfLand = .75f;
    // The halls of the robots fill theirs too, but no land lies under metal from end to end.
    private const float ShareOfMetal = .9f;

    private readonly TacticsMap _map;
    private readonly Dictionary<(int X, int Z), List<TacticsPlacement>> _floors = [];

    /// <summary>Whether this is open land. Otherwise it is a set of rooms with nothing round them.</summary>
    internal bool UnderSky { get; }

    internal TacticsGround(TacticsMap map)
    {
        _map = map;
        foreach (var placed in map.Placements)
        {
            if (map.Shapes[placed.Tile].Kind != TacticsTileKind.Floor || map.Shapes[placed.Tile].Traits.HasFlag(TacticsTraits.Nothing) || placed.Traits.HasFlag(TacticsTraits.Invisible)) continue;
            foreach (var cell in Cells(placed))
            {
                if (!_floors.TryGetValue(cell, out var here)) _floors[cell] = here = [];
                here.Add(placed);
            }
        }
        var space = (map.To.X - map.From.X) / Cell * ((map.To.Z - map.From.Z) / Cell);
        var metal = _floors.Values.Count(floors => floors.TrueForAll(floor => map.Shapes[floor.Tile].Matter == TacticsMatter.Metal));
        UnderSky = _floors.Count > space * ShareOfLand && metal < _floors.Count * ShareOfMetal;
    }

    // Estimate the outdoor datum from the most common exposed base level.
    // Roofs above a second floor and partial panels must keep their mesh.
    private int? _grade;

    internal bool AtGrade(TacticsPlacement floor)
    {
        // Some missions are laid a few units off the cells. Only what lies under the floor itself counts then.
        bool Under(TacticsPlacement other) => other != floor && other.To.Y <= floor.To.Y &&
            other.From.X < floor.To.X && floor.From.X < other.To.X && other.From.Z < floor.To.Z && floor.From.Z < other.To.Z;
        if (!UnderSky || floor.To - floor.From != new TacticsPoint(Cell, 1, Cell) ||
            Cells(floor).Any(cell => !_floors.TryGetValue(cell, out var stack) || !stack.Contains(floor) || stack.Exists(Under))) return false;
        _grade ??= _floors.Values.Select(group => group.Min(value => value.To.Y))
            .GroupBy(y => y).OrderByDescending(group => group.Count()).ThenBy(group => group.Key).First().Key;
        return floor.To.Y == _grade;
    }

    /// <summary>The height of the highest floor of every cell that has one, in units.</summary>
    internal Dictionary<(int X, int Z), int> Highest => _floors.ToDictionary(row => row.Key, row => row.Value.Max(floor => floor.To.Y));

    /// <summary>
    /// The game never painted the side of a cliff that faces away from its camera, and left it open. This finds every such side: an edge
    /// of earth or snow with lower ground in front of it.
    /// </summary>
    internal IEnumerable<TacticsBank> Banks()
    {
        foreach (var ((x, z), floors) in _floors)
            foreach (var floor in floors)
            {
                if (_map.Shapes[floor.Tile].Matter is not (TacticsMatter.Earth or TacticsMatter.Snow)) continue;
                foreach (var (outX, outZ) in ((int, int)[])[(1, 0), (-1, 0), (0, 1), (0, -1)])
                {
                    if (!_floors.TryGetValue((x + outX, z + outZ), out var beside) || beside.Any(other => Math.Abs(other.To.Y - floor.To.Y) <= Step)) continue;
                    var bottom = beside.Where(other => other.To.Y < floor.To.Y).Select(other => other.To.Y).DefaultIfEmpty(floor.To.Y).Max();
                    if (bottom == floor.To.Y) continue;
                    // Seen from outside in a space whose Z axis goes away from the viewer, right is where Z turned by a quarter points.
                    var (alongX, alongZ) = (-outZ, outX);
                    yield return new(floor, Edge(x, outX, alongX), Edge(z, outZ, alongZ), alongX, alongZ, outX, outZ, floor.To.Y, bottom);
                }
            }
    }

    private static int Edge(int cell, int outward, int along) =>
        cell * Cell + (outward > 0 || along < 0 ? Cell : 0) - outward * Inside;

    private static IEnumerable<(int X, int Z)> Cells(TacticsPlacement placed)
    {
        for (var x = placed.From.X / Cell; x <= (placed.To.X - 1) / Cell; x++)
            for (var z = placed.From.Z / Cell; z <= (placed.To.Z - 1) / Cell; z++) yield return (x, z);
    }
}
