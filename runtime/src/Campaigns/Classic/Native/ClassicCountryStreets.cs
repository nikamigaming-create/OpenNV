using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>How a road comes into a town: over its open ground, through the gaps between what stands there, to the nearest street.</summary>
internal sealed class ClassicCountryStreets
{
    private const int Side = 200;
    private readonly Vector2 _at;
    private readonly float[] _far = new float[ClassicHexGrid.Count];
    private readonly int[] _next = new int[ClassicHexGrid.Count];
    private readonly char[] _kinds = new char[ClassicHexGrid.Count];

    /// <summary>What lies on a hex: x stands in the way, s is street, a dot can be walked to and a comma cannot.</summary>
    internal char Kind(int tile) => _kinds[tile];

    internal ClassicCountryStreets(ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets, IReadOnlyList<string> tileNames, ClassicCountryPlace place)
    {
        _at = ClassicCountryMap.Ground(place.At);
        var level = catalog.Load(place.Ways[0].MapPath);
        var elevation = level.Map.EnteringElevation;
        var tiles = level.Map.Elevations[elevation];
        // People step aside and gates open; only what stands there for good is in the way.
        var ways = new ClassicMapNavigation(level.Map, level.Objects, elevation, row => row.Prototype.ObjectType == 1 || ClassicDoorWorld.IsDoor(row) ? false : null);
        bool Made(int square) => square >= 0 && square < tiles.Length && ((tiles[square] >> 16) & 0xfff) == 1 && (int)(tiles[square] & 0xfff) is var id && id != 1 && id < tileNames.Count &&
            assets.GroundBinding(tileNames[id]) is { Wild: false, Enclosed: false };
        var street = Enumerable.Range(0, tiles.Length).Select(square => Made(square) && Enumerable.Range(0, 25).Count(near => Made(square + near % 5 - 2 + (near / 5 - 2) * 100)) >= 12).ToArray();
        // Nobody drives to where nobody can walk.
        var reached = new HashSet<int>();
        var pending = new Queue<int>();
        var start = Enumerable.Range(0, ClassicHexGrid.Count).Where(ways.Walkable.Contains)
            .DefaultIfEmpty(level.Map.EnteringTile).MinBy(tile => Fo1HexMath.Center(tile).DistanceSquaredTo(Fo1HexMath.Center(level.Map.EnteringTile)));
        reached.Add(start);
        pending.Enqueue(start);
        while (pending.TryDequeue(out var tile)) foreach (var next in ClassicHexGrid.Neighbors(tile)) if (ways.Walkable.Contains(next) && reached.Add(next)) pending.Enqueue(next);
        var ends = reached.Where(tile => street[ClassicHexGrid.FloorIndex(tile)]).ToArray();
        if (ends.Length < 60) ends = [start];
        var tight = new float[ClassicHexGrid.Count];
        foreach (var tile in Enumerable.Range(0, ClassicHexGrid.Count).Where(ways.Blocked.Contains))
        {
            tight[tile] += 40;
            foreach (var near in ClassicHexGrid.Neighbors(tile))
            {
                tight[near] += 1.2f;
                foreach (var beyond in ClassicHexGrid.Neighbors(near)) tight[beyond] += .25f;
            }
        }
        for (var tile = 0; tile < _kinds.Length; tile++) _kinds[tile] = tight[tile] >= 40 ? 'x' : street[ClassicHexGrid.FloorIndex(tile)] ? 's' : reached.Contains(tile) ? '.' : ways.FloorBacked.Contains(tile) ? ',' : ' ';
        Array.Fill(_far, float.PositiveInfinity);
        Array.Fill(_next, -1);
        var open = new PriorityQueue<int, float>();
        foreach (var tile in ends)
        {
            _far[tile] = 0;
            open.Enqueue(tile, 0);
        }
        while (open.TryDequeue(out var tile, out var far))
        {
            if (far > _far[tile]) continue;
            foreach (var next in ClassicHexGrid.Neighbors(tile))
            {
                var price = far + 1 + tight[next] + (ways.FloorBacked.Contains(next) ? 0 : .6f);
                if (price >= _far[next]) continue;
                _far[next] = price;
                _next[next] = tile;
                open.Enqueue(next, price);
            }
        }
    }

    /// <summary>The way in for whoever comes from a spot of the world map: from the edge of the town's ground to its street, as spots of that map.</summary>
    internal Vector2[] From(Vector2 spot)
    {
        Vector2 Ground(int tile)
        {
            var center = Fo1HexMath.Center(tile) - ClassicCountry.Middle;
            return _at + new Vector2(center.X, center.Z);
        }
        var from = ClassicCountryMap.Ground(spot);
        var tile = Enumerable.Range(0, ClassicHexGrid.Count).Where(tile => tile % Side is 0 or Side - 1 || tile / Side is 0 or Side - 1).MinBy(tile => _far[tile] + Ground(tile).DistanceTo(from) * 1.25f);
        var way = new List<Vector2>();
        for (var step = 0; tile >= 0; tile = _next[tile], step++) if (step % 5 == 0 || _next[tile] < 0) way.Add(ClassicCountryMap.Map(Ground(tile)));
        // Hexes turn sharply; a road does not.
        for (var pass = 0; pass < 2 && way.Count > 2; pass++) way = [way[0], .. way.Zip(way.Skip(1), way.Skip(2)).Select(row => (row.First + row.Second * 2 + row.Third) / 4), way[^1]];
        return [.. way];
    }
}
