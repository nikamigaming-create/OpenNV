using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The backs of houses the original never drew. Where nobody was ever meant to go, a map carries its roof picture on the floor as well,
/// and past the edge of the view the building simply stops with no wall under it. In a land one can walk around in, those sides need
/// their walls, and what is behind them stays shut.
/// </summary>
internal sealed partial class ClassicOpenBacks
{
    /// <summary>One straight side: along which axis, on what line, from where to where, and on which hand the house lies.</summary>
    internal readonly record struct Side(bool AlongX, float At, float From, float To, int Inside);

    private const int Rows = 100;
    private const float Wide = 1.7320508f, Deep = 2;
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Fallout1NativeObjectGraph, Dictionary<int, ClassicOpenBacks>> Known = [];
    private static readonly ILookup<int, int> Tiles = Enumerable.Range(0, ClassicHexGrid.Count).ToLookup(ClassicHexGrid.FloorIndex);

    internal IReadOnlyList<Side> Sides { get; }
    /// <summary>The hexes nobody walks onto.</summary>
    internal IReadOnlySet<int> Hexes { get; }

    internal static ClassicOpenBacks Of(Fallout1NativeMap map, Fallout1NativeObjectGraph graph, int elevation)
    {
        var levels = Known.GetValue(graph, _ => []);
        lock (levels)
        {
            if (!levels.TryGetValue(elevation, out var backs)) levels.Add(elevation, backs = new(map, graph, elevation));
            return backs;
        }
    }

    private ClassicOpenBacks(Fallout1NativeMap map, Fallout1NativeObjectGraph graph, int elevation)
    {
        var tiles = map.Elevations[elevation];
        var sides = new List<Side>();
        var hexes = new HashSet<int>();
        Sides = sides;
        Hexes = hexes;
        var roofs = tiles.Select(tile => (tile >> 16) & 0xfff).Where(tile => tile > 1).ToHashSet();
        if (roofs.Count == 0) return;
        var roofed = tiles.Select(tile => ((tile >> 16) & 0xfff) > 1).ToArray();
        // Whoever stands or whatever lies somewhere shows that the place is a room.
        var used = graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0 && row.Prototype.ObjectType is 0 or 1).Select(row => ClassicHexGrid.FloorIndex(row.Tile)).ToHashSet();
        var shut = new bool[tiles.Length];
        var done = new bool[tiles.Length];
        for (var first = 0; first < tiles.Length; first++)
        {
            if (done[first] || !Painted(first)) continue;
            var house = new List<int> { first };
            done[first] = true;
            for (var at = 0; at < house.Count; at++)
                foreach (var next in Beside(house[at]))
                    if (!done[next] && Painted(next))
                    {
                        done[next] = true;
                        house.Add(next);
                    }
            if (house.Count >= 40 && !house.Any(used.Contains)) foreach (var square in house) shut[square] = true;
        }
        CarryOn(map, graph, elevation);
        if (!shut.Contains(true) && _carried.Count == 0) return;
        for (var square = 0; square < shut.Length; square++) if (shut[square]) foreach (var tile in Tiles[square]) hexes.Add(tile);
        // The painted floor and the roof over it are not always drawn to the same line, so a roof's edge counts two squares on.
        var near = shut.Select((held, square) => roofed[square] && (held || Beside(square).Any(next => shut[next] || Beside(next).Any(further => shut[further])))).ToArray();
        foreach (var ahead in new[] { -1, 1 })
            for (var line = 0; line < Rows; line++)
            {
                // Along a row the wall runs with X, along a column with Z.
                for (int column = 0, begun = -1; column <= Rows; column++)
                {
                    var open = column < Rows && Open(line, column, line + ahead, column);
                    if (open && begun < 0) begun = column;
                    if (open || begun < 0) continue;
                    var (first, last) = (Middle(line, begun), Middle(line, column - 1));
                    var towards = MathF.Sign(Middle(1, begun).Z - Middle(0, begun).Z) * ahead;
                    sides.Add(new(true, first.Z + towards * Deep / 2, Math.Min(first.X, last.X) - Wide / 2, Math.Max(first.X, last.X) + Wide / 2, -towards));
                    begun = -1;
                }
                for (int row = 0, begun = -1; row <= Rows; row++)
                {
                    var open = row < Rows && Open(row, line, row, line + ahead);
                    if (open && begun < 0) begun = row;
                    if (open || begun < 0) continue;
                    var (first, last) = (Middle(begun, line), Middle(row - 1, line));
                    var towards = MathF.Sign(Middle(begun, 1).X - Middle(begun, 0).X) * ahead;
                    sides.Add(new(false, first.X + towards * Wide / 2, Math.Min(first.Z, last.Z) - Deep / 2, Math.Max(first.Z, last.Z) + Deep / 2, -towards));
                    begun = -1;
                }
            }

        sides.AddRange(_carriedSides);

        // Where a wall or a door of the map's own stands close by, that is the wall; along the rest nobody walks through the new one.
        var own = graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0 && (row.Prototype.ObjectType == 3 || ClassicDoorWorld.IsDoor(row))).Select(row => (Spot: Center(row.Tile), Door: ClassicDoorWorld.IsDoor(row))).ToArray();
        foreach (var side in sides.ToArray())
        {
            float Along((float X, float Z) spot) => side.AlongX ? spot.X : spot.Z;
            float Off((float X, float Z) spot) => Math.Abs((side.AlongX ? spot.Z : spot.X) - side.At);
            var doors = own.Where(row => row.Door && Off(row.Spot) < 2.2f && Along(row.Spot) > side.From - .5f && Along(row.Spot) < side.To + .5f).Select(row => Along(row.Spot)).Order().ToArray();
            if (doors.Length > 0)
            {
                sides.Remove(side);
                var from = side.From;
                foreach (var door in doors.Append(side.To + 1))
                {
                    var to = Math.Min(side.To, door - 1);
                    if (to - from > .5f) sides.Add(side with { From = from, To = to });
                    from = Math.Max(from, door + 1);
                }
            }
        }
        foreach (var side in sides)
            for (var tile = 0; tile < ClassicHexGrid.Count; tile++)
            {
                var spot = Center(tile);
                var (along, off) = side.AlongX ? (spot.X, spot.Z - side.At) : (spot.Z, spot.X - side.At);
                if (along < side.From - .3f || along > side.To + .3f || Math.Abs(off) > .62f) continue;
                if (!used.Contains(ClassicHexGrid.FloorIndex(tile)) && !own.Any(row => Math.Abs(row.Spot.X - spot.X) < (side.AlongX ? .9f : 2.4f) && Math.Abs(row.Spot.Z - spot.Z) < (side.AlongX ? 2.4f : .9f))) hexes.Add(tile);
            }

        bool Painted(int square) => roofs.Contains(tiles[square] & 0xfff) && (roofed[square] || Beside(square).Any(next => roofed[next]));
        bool Open(int row, int column, int beyondRow, int beyondColumn) => near[row * Rows + column] && beyondRow is >= 0 and < Rows && beyondColumn is >= 0 and < Rows && !roofed[beyondRow * Rows + beyondColumn];
    }

    private static IEnumerable<int> Beside(int square)
    {
        if (square >= Rows) yield return square - Rows;
        if (square < Rows * (Rows - 1)) yield return square + Rows;
        if (square % Rows > 0) yield return square - 1;
        if (square % Rows < Rows - 1) yield return square + 1;
    }

    private static (float X, float Z) Center(int tile)
    {
        var at = Fallout1.Fo1HexMath.Center(tile);
        return (at.X, at.Z);
    }
    private static (float X, float Z) Middle(int row, int column)
    {
        var at = Fallout1.Fo1HexMath.FloorPatchCenter(row * Rows + column);
        return (at.X, at.Z);
    }
}
