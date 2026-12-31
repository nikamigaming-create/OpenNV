using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Walks all over every place of the campaign and measures its size, its edges and its exits.</summary>
internal static class PlaceSurvey
{
    // Somebody needs that much room to walk in, in units.
    private const int NarrowestWay = 16;
    // A way in lies as high as the land round the mission, or nearly so.
    private const int MostOffGround = 4;
    // The game's roads are that wide where they run off its maps. Whatever is wider is a square.
    private const int NarrowestRoad = 12, WidestRoad = 72;

    internal static void Run(string installPath)
    {
        using var install = new TacticsInstall(installPath);
        var content = new TacticsContent(install);
        var nodes = content.Campaign.Nodes.Where(node => node.Place is not null).ToArray();
        var measured = new TacticsPlaceSurvey[nodes.Length];
        Parallel.For(0, nodes.Length, new ParallelOptions { MaxDegreeOfParallelism = 4 }, number => measured[number] = Measure(install, content, nodes[number]));
        foreach (var place in measured) Console.WriteLine(Row(place));
        var written = TacticsSurvey.Places.Select(Row).ToHashSet();
        var changed = measured.Where(place => !written.Contains(Row(place))).Select(place => place.Mission).ToArray();
        if (changed.Length > 0 || written.Count != measured.Length)
            throw new InvalidDataException($"The survey in the code is not that of these missions: {string.Join(' ', changed)}.");
        Console.WriteLine($"OPENNV_TACTICS_SURVEY places={measured.Length} beneath={measured.Count(place => place.IsBeneath)} ways={measured.Sum(place => place.Ways.Length)} paved={measured.Sum(place => place.Ways.Count(way => way.Paved))}");
    }

    /// <summary>One place as it is written in the code.</summary>
    private static string Row(TacticsPlaceSurvey place)
    {
        var ways = place.Ways.Select(way => $"new(TacticsSide.{way.Side}, {way.At}, {way.Height}, {(way.Paved ? "true" : "false")})");
        return $"new(\"{place.Mission}\", new({place.Place.X}, {place.Place.Y}), {place.Across}, {place.Along}, {place.Ground}, {(place.UnderSky ? "true" : "false")}, "
            + $"({place.Reach.East}, {place.Reach.North}, {place.Reach.South}, {place.Reach.West}), ({place.Exits.Reached}, {place.Exits.All}), [{string.Join(", ", ways)}]),";
    }

    private static TacticsPlaceSurvey Measure(TacticsInstall install, TacticsContent content, TacticsNode node)
    {
        var mission = content.Mission(node.File);
        var map = mission.File.Map;
        var board = new TacticsBoard(map, TacticsGate.All(install, mission.File.Entities));
        var start = mission.Fixtures.First(fixture => fixture is { Part: TacticsStart, Placed: { Player: TacticsPlay.Human, Stand: not null } }).Placed.Stand!.Value.Place;
        if (!board.TryLand(TacticsSpot.OfMetres((start.X, start.Y, start.Z)), 6, out var first)) throw new InvalidDataException($"The squad cannot stand where {node.File} begins.");
        var reached = Walk(board, first);
        var painted = Painted(map);

        var edges = Enum.GetValues<TacticsSide>().ToDictionary(side => side, side => Edge(map, side, reached));
        var heights = edges.Values.SelectMany(edge => edge.Values).GroupBy(height => height).OrderByDescending(group => group.Count()).ThenBy(group => group.Key);
        var ground = heights.FirstOrDefault()?.Key ?? first.Y;
        var isUnderSky = new TacticsGround(map).UnderSky;
        var ways = !isUnderSky ? [] : edges.Select(edge => Best(map, edge.Key, edge.Value, ground, painted)).OfType<TacticsWay>().ToArray();
        int Metres(TacticsSide side) => (int)MathF.Round(edges[side].Count * TacticsPoint.Metres);
        var exits = map.Placements.Where(placed => placed.Traits.HasFlag(TacticsTraits.Exit)).ToArray();
        var columns = reached.ToLookup(foothold => (foothold.X, foothold.Z), foothold => foothold.Y);
        bool IsReached(TacticsPlacement exit) => Enumerable.Range(exit.From.X, exit.To.X - exit.From.X).Any(x =>
            Enumerable.Range(exit.From.Z, exit.To.Z - exit.From.Z).Any(z => columns[(x, z)].Any(y => Math.Abs(y - exit.To.Y) <= TacticsBoard.Drop)));
        return new(Path.GetFileNameWithoutExtension(node.File), node.Place!.Value, map.To.X - map.From.X, map.To.Z - map.From.Z, ground, isUnderSky,
            (Metres(TacticsSide.East), Metres(TacticsSide.North), Metres(TacticsSide.South), Metres(TacticsSide.West)), (exits.Count(IsReached), exits.Length), ways);
    }

    private static HashSet<TacticsFoothold> Walk(TacticsBoard board, TacticsFoothold first)
    {
        var climbs = TacticsClimb.All(board).ToLookup(climb => climb.From);
        var reached = new HashSet<TacticsFoothold> { first };
        var open = new Stack<TacticsFoothold>(reached);
        while (open.TryPop(out var here))
        {
            foreach (var (x, z) in new[] { (1, 0), (-1, 0), (0, 1), (0, -1) })
                if (board.TryStand(here.X + x, here.Z + z, here.Y, 7, out var next) && reached.Add(next)) open.Push(next);
            foreach (var climb in climbs[here])
                if (reached.Add(climb.To)) open.Push(climb.To);
        }
        return reached;
    }

    /// <summary>The height of the highest ground that can be walked to at every point of a side.</summary>
    private static SortedDictionary<int, int> Edge(TacticsMap map, TacticsSide side, HashSet<TacticsFoothold> reached)
    {
        var edge = new SortedDictionary<int, int>();
        foreach (var foothold in reached)
        {
            var isThere = side switch
            {
                TacticsSide.East => foothold.X == map.To.X - 1,
                TacticsSide.North => foothold.Z == map.To.Z - 1,
                TacticsSide.South => foothold.Z == map.From.Z + 1,
                _ => foothold.X == map.From.X + 1,
            };
            if (!isThere) continue;
            var at = IsAcross(side) ? foothold.X : foothold.Z;
            edge[at] = Math.Max(edge.GetValueOrDefault(at), foothold.Y);
        }
        return edge;
    }

    private static bool IsAcross(TacticsSide side) => side is TacticsSide.North or TacticsSide.South;

    /// <summary>The folder with the picture of the highest floor of every cell, by which one knows a road.</summary>
    private static Dictionary<(int X, int Z), string> Painted(TacticsMap map)
    {
        var highest = new Dictionary<(int, int), (int Height, string Folder)>();
        foreach (var placed in map.Placements)
        {
            if (map.Shapes[placed.Tile].Kind != TacticsTileKind.Floor || placed.Traits.HasFlag(TacticsTraits.Invisible)) continue;
            var folder = Path.GetFileName(Path.GetDirectoryName(map.Names[placed.Tile])) ?? "";
            for (var x = placed.From.X / TacticsGround.Cell; x <= (placed.To.X - 1) / TacticsGround.Cell; x++)
                for (var z = placed.From.Z / TacticsGround.Cell; z <= (placed.To.Z - 1) / TacticsGround.Cell; z++)
                    if (!highest.TryGetValue((x, z), out var known) || known.Height < placed.To.Y) highest[(x, z)] = (placed.To.Y, folder);
        }
        return highest.ToDictionary(cell => cell.Key, cell => cell.Value.Folder);
    }

    /// <summary>A road that leads out, the widest of them, or else the middle of the widest open stretch.</summary>
    private static TacticsWay? Best(TacticsMap map, TacticsSide side, SortedDictionary<int, int> edge, int ground, Dictionary<(int X, int Z), string> painted)
    {
        bool IsRoad(int at)
        {
            var (x, z) = side switch
            {
                TacticsSide.East => (map.To.X - 1, at),
                TacticsSide.North => (at, map.To.Z - 1),
                TacticsSide.South => (at, map.From.Z + 1),
                _ => (map.From.X + 1, at),
            };
            return painted.GetValueOrDefault((x / TacticsGround.Cell, z / TacticsGround.Cell)) == "Road";
        }

        var level = edge.Where(point => Math.Abs(point.Value - ground) <= MostOffGround).Select(point => point.Key).ToArray();
        var roads = Runs(level.Where(IsRoad)).Where(run => run.Length is >= NarrowestRoad and <= WidestRoad).ToArray();
        var isPaved = roads.Length > 0;
        var best = (isPaved ? roads : Runs(level).Where(run => run.Length >= NarrowestWay)).OrderByDescending(run => run.Length).ThenBy(run => run.From).FirstOrDefault();
        if (best.Length == 0) return null;
        var middle = best.From + best.Length / 2;
        return new(side, middle - (IsAcross(side) ? map.From.X : map.From.Z), edge[middle], isPaved);
    }

    private static List<(int From, int Length)> Runs(IEnumerable<int> points)
    {
        var runs = new List<(int From, int Length)>();
        foreach (var point in points)
        {
            if (runs.Count > 0 && runs[^1].From + runs[^1].Length == point) runs[^1] = (runs[^1].From, runs[^1].Length + 1);
            else runs.Add((point, 1));
        }
        return runs;
    }
}
