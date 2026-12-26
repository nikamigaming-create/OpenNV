using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Houses at the top of the original's view: their floor and both their side walls run on, but the roof stops where the picture did
/// and there is no wall at the back. The roof is carried on over the rest of the floor and the house is shut behind it.
/// </summary>
internal sealed partial class ClassicOpenBacks
{
    private readonly Dictionary<int, uint> _carried = [];
    private readonly List<Side> _carriedSides = [];

    /// <summary>The squares of the level with the roofs that were carried on.</summary>
    internal uint[] Roofed(uint[] tiles)
    {
        if (_carried.Count == 0) return tiles;
        var whole = (uint[])tiles.Clone();
        foreach (var (square, roof) in _carried) whole[square] = whole[square] & 0xf000ffff | roof << 16;
        return whole;
    }

    private void CarryOn(Fallout1NativeMap map, Fallout1NativeObjectGraph graph, int elevation)
    {
        const int Deepest = 9;
        var tiles = map.Elevations[elevation];
        uint Roof(int square) => (uint)(tiles[square] >> 16) & 0xfff;
        int Floor(int square) => (int)(tiles[square] & 0xfff);
        // A floor that mostly lies under roofs is a floor of rooms.
        var all = new Dictionary<int, int>();
        var under = new Dictionary<int, int>();
        for (var square = 0; square < tiles.Length; square++)
        {
            all[Floor(square)] = all.GetValueOrDefault(Floor(square)) + 1;
            if (Roof(square) > 1) under[Floor(square)] = under.GetValueOrDefault(Floor(square)) + 1;
        }
        bool Room(int square) => Roof(square) <= 1 && Floor(square) != 1 && under.GetValueOrDefault(Floor(square)) >= .3f * all[Floor(square)];
        var walls = graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0 && row.Prototype.ObjectType == 3 && (row.Flags & 1) == 0).Select(row => Center(row.Tile)).ToArray();
        var seen = new bool[tiles.Length];
        for (var first = 0; first < tiles.Length; first++)
        {
            if (seen[first] || Roof(first) <= 1) continue;
            var house = new List<int> { first };
            seen[first] = true;
            for (var at = 0; at < house.Count; at++) foreach (var next in Beside(house[at])) if (!seen[next] && Roof(next) > 1)
            {
                seen[next] = true;
                house.Add(next);
            }
            if (house.Count < 12) continue;
            var rest = new Dictionary<int, uint>();
            var edge = house;
            for (var deep = 0; deep < Deepest && edge.Count > 0; deep++)
            {
                var next = new List<int>();
                foreach (var square in edge)
                {
                    var above = square - Rows;
                    if (above < 0 || rest.ContainsKey(above) || !Room(above)) continue;
                    var roof = rest.TryGetValue(square, out var carried) ? carried : Roof(square);
                    rest.Add(above, roof);
                    next.Add(above);
                    foreach (var way in new[] { -1, 1 })
                        for (var aside = above + way; aside >= 0 && aside < tiles.Length && aside / Rows == above / Rows && !rest.ContainsKey(aside) && Room(aside); aside += way)
                        {
                            rest.Add(aside, roof);
                            next.Add(aside);
                        }
                }
                edge = next;
            }
            if (rest.Count < 5) continue;
            int top = rest.Keys.Min(square => square / Rows), bottom = rest.Keys.Max(square => square / Rows), low = rest.Keys.Min(square => square % Rows), high = rest.Keys.Max(square => square % Rows);
            // One plain rectangle, no scatter of odd squares.
            if (rest.Count < .6f * (bottom - top + 1) * (high - low + 1)) continue;
            var (one, other) = (Middle(top, low), Middle(bottom, high));
            float x0 = Math.Min(one.X, other.X) - Wide / 2, x1 = Math.Max(one.X, other.X) + Wide / 2, z0 = Math.Min(one.Z, other.Z) - Deep / 2, z1 = Math.Max(one.Z, other.Z) + Deep / 2;
            float Stands(float x) => walls.Where(wall => Math.Abs(wall.X - x) < 1.5f && wall.Z > z0 - .6f && wall.Z < z1 + .6f).Select(wall => MathF.Round(wall.Z)).Distinct().Count() / (z1 - z0);
            var back = walls.Where(wall => Math.Abs(wall.Z - z0) < 1.6f && wall.X > x0 && wall.X < x1).Select(wall => MathF.Round(wall.X / .87f)).Distinct().Count() * .87f / (x1 - x0);
            if (Stands(x0) < .6f || Stands(x1) < .6f || back >= .3f) continue;
            foreach (var (square, roof) in rest) _carried[square] = roof;
            // The far corner of the rectangle belongs to the house as well where the roof left a step in it.
            var over = house.GroupBy(square => Roof(square)).OrderByDescending(row => row.Count()).First().Key;
            for (var row = top; row <= bottom; row++) for (var column = low; column <= high; column++) if (Roof(row * Rows + column) <= 1 && Floor(row * Rows + column) != 1) _carried.TryAdd(row * Rows + column, over);
            _carriedSides.Add(new(true, z0, x0, x1, 1));
        }
    }
}
