using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>How a road comes into a town: over its open ground, through the gaps between what stands there, to the nearest street.</summary>
internal sealed class ClassicCountryStreets
{
    private readonly int[] _entries;
    private readonly string _map;
    private readonly int _elevation;
    private readonly HashSet<int> _exits;
    internal int ExteriorLinks => _exits.Count;
    internal static bool Blocks(ClassicCountryStreets? street, ClassicWorldPreview world, int tile) =>
        world.Navigation.Blocked.Contains(tile) && (street == null || world.MapName != street._map ||
            world.MapElevation != street._elevation || !street._exits.Contains(tile));

    internal bool Sealed => _entries.Length == 0;
    private readonly Vector2 _at;
    private readonly ClassicGorge? _gorge;
    private readonly ClassicHexSet _occupied;
    private readonly float[] _far = new float[ClassicHexGrid.Count];
    private readonly int[] _next = new int[ClassicHexGrid.Count];
    private readonly char[] _kinds = new char[ClassicHexGrid.Count];

    /// <summary>What lies on a hex: x stands in the way, s is street, a dot can be walked to and a comma cannot.</summary>
    internal char Kind(int tile) => _kinds[tile];

    internal ClassicCountryStreets(ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets, IReadOnlyList<string> tileNames, ClassicCountryPlace place, ClassicArtCache art)
    {
        _at = ClassicCountryMap.Ground(place.At);
        var level = catalog.Load(place.Ways[0].MapPath);
        var entrance = place.Ways[0].Resolve(catalog);
        var elevation = entrance.Elevation;
        _map = level.Map.Name;
        _elevation = elevation;
        var tiles = level.Map.Elevations[elevation];
        // A flat backdrop may depict a real drop. Resolve the crossing with the same
        // floor evidence and navigation as the MAP, before planning any street.
        var ids = tiles.Select(value => (int)(value & 0xfff)).ToArray();
        var initial = new ClassicMapNavigation(level.Map, level.Objects, elevation);
        _gorge = ClassicGorge.Find(assets.Recipe.Gorge, ids, tileNames, art, initial, profileOnly: true);
        bool Void(int tile) => _gorge?.Open(Fo1HexMath.Center(tile)) == true;
        // People step aside and gates open; only what stands there for good is in the way.
        var ways = new ClassicMapNavigation(level.Map, level.Objects, elevation, row => row.Prototype.ObjectType == 1 || ClassicDoorWorld.IsDoor(row) ? false : null);
        bool Made(int square) => square >= 0 && square < tiles.Length && ((tiles[square] >> 16) & 0xfff) == 1 && (int)(tiles[square] & 0xfff) is var id && id != 1 && id < tileNames.Count &&
            assets.GroundBinding(tileNames[id]) is { Wild: false, Enclosed: false };
        var street = Enumerable.Range(0, tiles.Length).Select(square => Made(square) && Enumerable.Range(0, 25).Count(near => Made(square + near % 5 - 2 + (near / 5 - 2) * 100)) >= 12).ToArray();
        // Nobody drives to where nobody can walk.
        var reached = new HashSet<int>();
        var pending = new Queue<int>();
        var start = Enumerable.Range(0, ClassicHexGrid.Count).Where(tile => ways.Walkable.Contains(tile) && !Void(tile))
            .DefaultIfEmpty(entrance.Tile).MinBy(tile => Fo1HexMath.Center(tile).DistanceSquaredTo(Fo1HexMath.Center(entrance.Tile)));
        reached.Add(start);
        pending.Enqueue(start);
        while (pending.TryDequeue(out var tile)) foreach (var next in ClassicHexGrid.Neighbors(tile)) if (ways.Walkable.Contains(next) && !Void(next) && reached.Add(next)) pending.Enqueue(next);
        _exits = ClassicCountryBoundary.Find(catalog, level, elevation, ways, reached);
        var blocked = _exits.Count == 0 ? ways.Blocked : ways.Blocked.Without(new ClassicHexSet(_exits));
        if (_gorge is not null) blocked = blocked.With(new ClassicHexSet(Enumerable.Range(0, ClassicHexGrid.Count).Where(Void)));
        // Avoid painting a street through the first occupant of a hex. A moving
        // resident or a gate still permits the only approach through an enclosure.
        _occupied = initial.Blocked.Without(ways.Blocked).Without(new ClassicHexSet(_exits));
        var ends = reached.Where(tile => street[ClassicHexGrid.FloorIndex(tile)]).ToArray();
        if (ends.Length < 60) ends = [start];
        else
        {
            var vacant = ends.Where(tile => !_occupied.Contains(tile)).ToArray();
            if (vacant.Length > 0) ends = vacant;
        }
        var tight = new float[ClassicHexGrid.Count];
        foreach (var tile in Enumerable.Range(0, ClassicHexGrid.Count).Where(blocked.Contains))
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
                if (blocked.Contains(next)) continue;
                var price = far + 1 + tight[next] + (ways.FloorBacked.Contains(next) ? 0 : .6f) + (_occupied.Contains(next) ? 42 : 0);
                if (price >= _far[next]) continue;
                _far[next] = price;
                _next[next] = tile;
                open.Enqueue(next, price);
            }
        }
        _entries = [.. Enumerable.Range(0, ClassicHexGrid.Count)
            .Where(tile => ClassicHexGrid.Outermost(tile) && float.IsFinite(_far[tile]) && !blocked.Contains(tile))];
    }

    /// <summary>The way in for whoever comes from a spot of the world map: from the edge of the town's ground to its street, as spots of that map.</summary>
    internal Vector2[] From(Vector2 spot)
    {
        Vector2 Ground(int tile)
        {
            var center = Fo1HexMath.Center(tile) - ClassicCountry.Middle;
            return _at + new Vector2(center.X, center.Z);
        }
        var origin = ClassicCountryMap.Ground(spot);
        var tile = _entries.OrderBy(candidate => _far[candidate] + Ground(candidate).DistanceTo(origin) * 1.25f)
            .FirstOrDefault(candidate => Clear(origin, Ground(candidate)), -1);
        var route = new List<Vector2>();
        if (tile < 0)
        {
            // A fence may cover a whole side. Go around an outside corner to reach
            // another side. Never replace an unreachable entrance by the town centre.
            var x = Vector2.Right * (ClassicCountryMap.HalfAcross + 2);
            var y = Vector2.Down * (ClassicCountryMap.HalfAlong + 2);
            Vector2[] corners = [_at - x - y, _at + x - y, _at + x + y, _at - x + y];
            var around = from first in corners
                         where Clear(origin, first)
                         from last in corners
                         where first == last || Clear(first, last)
                         from entry in _entries
                         let cost = _far[entry] + origin.DistanceTo(first) + first.DistanceTo(last) + last.DistanceTo(Ground(entry))
                         orderby cost, entry
                         select (first, last, entry);
            foreach (var (first, last, entry) in around)
            {
                if (!Clear(last, Ground(entry))) continue;
                tile = entry;
                route.Add(first);
                if (first != last) route.Add(last);
                break;
            }
            if (tile < 0)
            {
                var stop = Enumerable.Range(0, ClassicHexGrid.Count)
                    .Where(candidate => ClassicHexGrid.Outermost(candidate) && _kinds[candidate] != 'x')
                    .OrderBy(candidate => origin.DistanceSquaredTo(Ground(candidate)))
                    .FirstOrDefault(candidate => Clear(origin, Ground(candidate)), -1);
                if (stop >= 0) return [ClassicCountryMap.Map(Ground(stop))];
                var boundary = (origin - _at).Clamp(-x - y, x + y) + _at;
                return [ClassicCountryMap.Map(boundary)];
            }
        }
        for (; tile >= 0; tile = _next[tile]) route.Add(Ground(tile));

        // A shortcut across the inside of a bend can run straight through a wall.
        // Start with the legal hex path, shorten a chord only until it clears, then
        // round bends only when both segments still fit between the same obstacles.
        var way = new List<Vector2> { route[0] };
        for (var first = 0; first + 1 < route.Count;)
        {
            var last = Math.Min(first + 5, route.Count - 1);
            while (last > first + 1 && !Clear(route[first], route[last])) last--;
            way.Add(route[last]);
            first = last;
        }
        for (var pass = 0; pass < 2; pass++)
            for (var i = 1; i + 1 < way.Count; i++)
            {
                var corner = (way[i - 1] + 2 * way[i] + way[i + 1]) / 4;
                if (Clear(way[i - 1], corner) && Clear(corner, way[i + 1])) way[i] = corner;
            }
        return [.. way.Select(ClassicCountryMap.Map)];
    }

    internal bool ClearChord(Vector2 a, Vector2 b) => Clear(ClassicCountryMap.Ground(a), ClassicCountryMap.Ground(b));

    private bool Clear(Vector2 a, Vector2 b)
    {
        var half = new Vector2(ClassicCountryMap.HalfAcross + 1, ClassicCountryMap.HalfAlong + 1);
        var low = (a.Min(b) - _at).Max(-half);
        var high = (a.Max(b) - _at).Min(half);
        if (low.X > high.X || low.Y > high.Y) return true;
        var count = Math.Max(1, Mathf.CeilToInt(a.DistanceTo(b) * 10));
        var side = (b - a).Normalized().Orthogonal() * .22f;
        for (var i = 0; i <= count; i++)
        {
            var point = a.Lerp(b, (float)i / count) - _at;
            if (Blocked(point) || Blocked(point + side) || Blocked(point - side)) return false;
        }
        return true;

        bool Blocked(Vector2 ground)
        {
            var at = ClassicCountry.Middle + new Vector3(ground.X, 0, ground.Y);
            var tile = Fo1HexMath.NearestTile(at);
            return _gorge?.Open(at) == true || tile >= 0 && (_kinds[tile] == 'x' || _occupied.Contains(tile));
        }
    }
}
