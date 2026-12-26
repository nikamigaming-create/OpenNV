using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicFloorSeries(string Prefix, int Count);
internal sealed record ClassicFloorAssembly(string Model, ClassicFloorSeries[] Series,
    int PivotScreenX, int PivotScreenY, ClassicStairs[] Flights);
internal sealed record ClassicStairs(float Left, float Right, float Back, float Front,
    float Height, int Steps = 0, float Tread = 0);

/// <summary>
/// Visual footing is shared by the hex cursor, picking, ground objects, eyes
/// and player. Only MAP/PRO and runtime object state determine traversability.
/// </summary>
internal sealed class ClassicGroundRelief
{
    private readonly record struct Surface(float Left, float Right, float Back, float Front, float Top)
    {
        internal bool Contains(Vector3 p) => p.X >= Left && p.X < Right && p.Z >= Back && p.Z < Front;
    }

    private readonly List<Surface> _surfaces = [];
    private readonly List<(Vector3 Origin, ClassicStairs Flight)> _stairs = [];
    private readonly HashSet<int> _covered = [];
    private readonly List<Vector3> _pivots = [];
    internal bool Covered(int id) => _covered.Contains(id);
    internal bool ContainsAssembly => _pivots.Count > 0;

    // Only the substrate below a physically rebuilt mosaic is substituted.
    // Extend contiguous soil from the sides so the footprint is not a solid
    // rectangular stamp, nor a second image of the raised stairs.
    internal int[] Substrate(int[] tiles, IReadOnlyDictionary<int, ClassicGroundBinding?> profiles)
    {
        if (!ContainsAssembly) return tiles;
        var result = tiles.ToArray();
        var pending = new Queue<int>();
        for (var i = 0; i < tiles.Length; i++)
            if (!Covered(tiles[i]) && profiles.GetValueOrDefault(tiles[i]) is { Enclosed: false, GravelDensity: > 0 })
                pending.Enqueue(i);
        var width = Fo1HexMath.FloorWidth;
        while (pending.TryDequeue(out var cell))
        {
            void Fill(int next)
            {
                if (next < 0 || next >= tiles.Length || !Covered(result[next])) return;
                result[next] = result[cell];
                pending.Enqueue(next);
            }
            if (cell % width > 0) Fill(cell - 1);
            if (cell % width < width - 1) Fill(cell + 1);
            Fill(cell - width);
            Fill(cell + width);
        }
        if (result.Any(Covered)) throw new InvalidDataException("Missing soil around a raised floor mosaic.");
        return result;
    }

    /// <summary>Carries the soil at the edge of a map outwards over every square without a floor.</summary>
    internal static bool Extend(int[] tiles, IReadOnlyDictionary<int, ClassicGroundBinding?> profiles, Func<int, bool> plain)
    {
        const int empty = 1;
        var width = Fo1HexMath.FloorWidth;
        bool Soil(int id) => id != empty && profiles.GetValueOrDefault(id) is { Enclosed: false, Paved: false, GravelDensity: > 0 };
        // A marked edge is a single row of squares with soil beside it.
        var marks = tiles.Distinct().Where(id => profiles.GetValueOrDefault(id) is null or { Enclosed: true } && plain(id)).ToHashSet();
        foreach (var index in Enumerable.Range(0, tiles.Length).Where(index => marks.Contains(tiles[index])).ToArray())
            if (new[] { index - 1, index + 1, index - width, index + width }.Any(next => next >= 0 && next < tiles.Length && Soil(tiles[next]))) tiles[index] = empty;
        var nearest = new int[tiles.Length];
        Array.Fill(nearest, -1);
        var pending = new Queue<int>(Enumerable.Range(0, tiles.Length).Where(index => Soil(tiles[index])));
        if (pending.Count == 0) return false;
        foreach (var index in pending) nearest[index] = index;
        while (pending.TryDequeue(out var cell))
            foreach (var next in new[] { cell % width > 0 ? cell - 1 : -1, cell % width < width - 1 ? cell + 1 : -1, cell - width, cell + width })
                if (next >= 0 && next < tiles.Length && nearest[next] < 0 && tiles[next] == empty)
                {
                    nearest[next] = nearest[cell];
                    pending.Enqueue(next);
                }
        var source = tiles.ToArray();
        for (var index = 0; index < tiles.Length; index++)
        {
            if (source[index] != empty || nearest[index] < 0) continue;
            // Mirrored at the edge, so that one square is not smeared out into a stripe.
            var edge = nearest[index];
            int x = 2 * (edge % width) - index % width, y = 2 * (edge / width) - index / width;
            var mirror = x >= 0 && x < width && y >= 0 && y < width ? source[y * width + x] : empty;
            tiles[index] = Soil(mirror) ? mirror : source[edge];
        }
        return true;
    }

    /// <summary>Lays the nearest floor under every spot without one that can be walked to.</summary>
    internal static void Fill(int[] tiles, ClassicMapNavigation ways)
    {
        const int empty = 1;
        var width = Fo1HexMath.FloorWidth;
        var reached = new HashSet<int>();
        var pending = new Queue<int>();
        foreach (var tile in ways.FloorBacked) if (ways.Walkable.Contains(tile) && reached.Add(tile)) pending.Enqueue(tile);
        while (pending.TryDequeue(out var tile)) foreach (var next in Fo1HexMath.Neighbors(tile)) if (ways.Walkable.Contains(next) && reached.Add(next)) pending.Enqueue(next);
        var bare = reached.Select(ClassicHexGrid.FloorIndex).Where(index => tiles[index] == empty).ToHashSet();
        if (bare.Count == 0) return;
        // One square further, so that nobody stands on the very edge.
        foreach (var index in bare.ToArray()) foreach (var next in new[] { index - 1, index + 1, index - width, index + width }) if (next >= 0 && next < tiles.Length && tiles[next] == empty) bare.Add(next);
        var from = new int[tiles.Length];
        Array.Fill(from, -1);
        var spread = new Queue<int>();
        for (var index = 0; index < tiles.Length; index++) if (tiles[index] != empty)
        {
            from[index] = tiles[index];
            spread.Enqueue(index);
        }
        while (spread.TryDequeue(out var cell))
            foreach (var next in new[] { cell % width > 0 ? cell - 1 : -1, cell % width < width - 1 ? cell + 1 : -1, cell - width, cell + width })
                if (next >= 0 && next < tiles.Length && from[next] < 0)
                {
                    from[next] = from[cell];
                    spread.Enqueue(next);
                }
        foreach (var index in bare) if (from[index] >= 0) tiles[index] = from[index];
    }

    internal void Add(Vector3 origin, ClassicStairs flight)
    {
        if (!origin.IsFinite() || !float.IsFinite(flight.Left + flight.Right + flight.Back + flight.Front +
                flight.Height + flight.Tread) || flight.Left >= flight.Right || flight.Front <= flight.Back ||
            flight.Height <= 0 || flight.Steps < 0 || flight.Steps > 0 && flight.Tread <= 0 ||
            flight.Steps * flight.Tread > flight.Front - flight.Back)
            throw new InvalidDataException("Invalid authored ground support.");
        if (flight.Steps > 0) _stairs.Add((origin, flight));
        var last = flight.Front;
        void Plate(float back, float front, float height) => _surfaces.Add(new Surface(origin.X + flight.Left,
            origin.X + flight.Right, origin.Z + back, origin.Z + front, origin.Y + height));
        for (var i = 1; i <= flight.Steps; i++)
        {
            var back = flight.Front - i * flight.Tread;
            Plate(back, last, flight.Height * i / flight.Steps);
            last = back;
        }
        if (last > flight.Back) Plate(flight.Back, last, flight.Height);
    }

    internal ClassicGorge? Gorge { get; set; }
    internal Vector3 Foot(Vector3 point)
    {
        foreach (var surface in _surfaces)
            if (surface.Contains(point)) point.Y = Math.Max(point.Y, surface.Top);
        if (Gorge is not null) point.Y -= Gorge.Sag(point);
        return point;
    }

    // Draw the board on the plane passing through the front edges of the
    // treads. Body contact and picking still use the individual plates.
    internal Vector3 GridFoot(Vector3 point)
    {
        var support = Foot(point);
        foreach (var (origin, flight) in _stairs)
        {
            var local = point - origin;
            if (local.X < flight.Left || local.X > flight.Right || local.Z < flight.Back ||
                local.Z > flight.Front + flight.Tread) continue;
            var step = 1 + (flight.Front - local.Z) / flight.Tread;
            support.Y = Math.Max(support.Y, origin.Y + flight.Height * Math.Clamp(step / flight.Steps, 0, 1));
        }
        return support;
    }

    internal int Pick(Vector3 origin, Vector3 ray) =>
        Intersection(origin, ray) is { } hit ? Fo1HexMath.NearestTile(hit) : -1;

    internal Vector3? Intersection(Vector3 origin, Vector3 ray)
    {
        if (!origin.IsFinite() || !ray.IsFinite() || ray.Y >= -.00001f) return null;
        var distance = -origin.Y / ray.Y;
        if (distance < 0) return null;
        foreach (var surface in _surfaces)
        {
            var along = (surface.Top - origin.Y) / ray.Y;
            if (along >= 0 && along < distance && surface.Contains(origin + ray * along)) distance = along;
        }
        return origin + ray * distance;
    }

    internal Vector3 Place(Node3D component, Vector3 position)
    {
        // A tall upper fragment's base does not necessarily rest on the step
        // directly below its center. Qualify its common assembly origin.
        if (component.HasMeta("authored_reference_offset"))
        {
            var pivot = position + component.GetMeta("authored_reference_offset").AsVector3();
            foreach (var origin in _pivots)
                if (pivot.DistanceTo(origin) < .002f) return position + Vector3.Up * Foot(origin).Y;
        }
        return Foot(position);
    }

    internal void Load(Node3D parent, ClassicOwnedWorldAssets assets, IReadOnlyList<string> names, int[] floorIds)
    {
        if (assets.Recipe.FloorAssemblies is not { Length: > 0 } assemblies) return;
        var squares = Enumerable.Range(0, floorIds.Length)
            .Where(i => floorIds[i] != 1 && floorIds[i] < names.Count)
            .ToLookup(i => names[floorIds[i]], StringComparer.OrdinalIgnoreCase);
        foreach (var assembly in assemblies)
        {
            if (assembly.Series.Length == 0) throw new InvalidDataException("Missing floor art series.");
            var source = assembly.Series.SelectMany(series =>
                Enumerable.Range(1, series.Count).Select(i => $"{series.Prefix}{i:000}.frm")).ToArray();
            if (!squares.Contains(source[0])) continue;
            if (source.Any(name => squares[name].Count() != 1))
                throw new NotSupportedException($"Partial or repeated floor assembly beginning at {source[0]}.");
            var marker = squares[source[0]].Single();
            var projection = ClassicMapProjection.FloorScreen(marker);
            var pivot = ClassicMapProjection.World(projection.X + 40 + assembly.PivotScreenX,
                projection.Y + 18 + assembly.PivotScreenY);
            var origin = new Vector3((float)pivot.X, 0, (float)pivot.Z);
            var surface = assets.Recipe.OutdoorStone ?? throw new InvalidDataException("Masonry surface is missing.");
            var root = ClassicAuthoredScenery.LoadModel("res://assets/classic/" + assembly.Model);
            parent.AddChild(root);
            root.Name = "ClassicFloorAssembly";
            root.Position = origin;
            root.Scale = new(-1, 1, 1);
            root.SetMeta("source_marker", marker);
            root.SetMeta("source_tile_count", source.Length);
            ClassicAssembly.Dress(root, assets.Material(surface), []);
            foreach (var part in root.FindChildren("*", "MeshInstance3D", true, false).Prepend(root).OfType<MeshInstance3D>())
                part.Layers = ClassicWorldPreview.ModelLayer;
            foreach (var flight in assembly.Flights) Add(origin, flight with { Left = -flight.Right, Right = -flight.Left });
            foreach (var name in source) _covered.Add(floorIds[squares[name].Single()]);
            _pivots.Add(origin);
        }
    }
}
