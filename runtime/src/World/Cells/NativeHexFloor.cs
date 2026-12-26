using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Cells;

// A stable player-sized axial lattice shared across resident CELL boundaries.
// Several storeys may occupy one column. A NAVM triangle supplies a candidate
// surface only. Collision against the live character still admits every move.
internal sealed class NativeHexFloor(float spacing = 1f)
{
    internal float Spacing { get; } = spacing > 0 && float.IsFinite(spacing)
        ? spacing : throw new ArgumentOutOfRangeException(nameof(spacing));
    internal Vector3 Ground(Vector2I address) => Center(address) * Spacing;
    internal Vector2I AddressFor(Vector3 point) => Nearest(point / Spacing);
    internal static readonly Vector2I[] Sides =
        [new(0, -1), new(-1, 0), new(-1, 1), new(0, 1), new(1, 0), new(1, -1)];

    internal sealed class Tile(Vector2I address, Vector3 center, Vector3 normal)
    {
        internal readonly Vector2I Address = address;
        internal readonly Vector3 Center = center;
        internal readonly Vector3 Normal = normal;
    }

    private readonly Dictionary<Vector2I, List<Tile>> _columns = [];
    internal int Count { get; private set; }
    internal int Columns => _columns.Count;
    internal IEnumerable<Tile> Tiles => _columns.Values.SelectMany(tiles => tiles);

    internal static Vector3 Center(Vector2I address) =>
        new(address.X * Fo1HexMath.ColumnSpacingMeters, 0, address.Y + address.X * .5f);

    internal static int Distance(Vector2I first, Vector2I second)
    {
        var d = first - second;
        return Math.Max(Math.Abs(d.X + d.Y), Math.Max(Math.Abs(d.X), Math.Abs(d.Y)));
    }

    internal static Vector2I Nearest(Vector3 point)
    {
        var q = point.X / Fo1HexMath.ColumnSpacingMeters;
        var r = point.Z - q * .5f;
        var s = -q - r;
        int x = Mathf.RoundToInt(q), y = Mathf.RoundToInt(r), z = Mathf.RoundToInt(s);
        float dx = Math.Abs(x - q), dy = Math.Abs(y - r), dz = Math.Abs(z - s);
        if (dx > dy && dx > dz) x = -y - z;
        else if (dy > dz) y = -x - z;
        return new(x, y);
    }

    // Overlapping source triangles can describe both a moving cover
    // and the flight it uncovers. Keep the alternatives for live support
    // checks and path search, while presenting one tile per column.
    internal IReadOnlyList<Tile> Column(Vector2I address) =>
        _columns.TryGetValue(address, out var tiles) ? tiles : Array.Empty<Tile>();

    internal Tile? At(Vector2I address, float y, float tolerance)
    {
        if (!_columns.TryGetValue(address, out var column)) return null;
        Tile? best = null;
        foreach (var tile in column)
        {
            float gap = Math.Abs(tile.Center.Y - y);
            if (gap > tolerance) continue;
            best = tile;
            tolerance = gap;
        }
        return best;
    }

    // Flat individual treads can still be part of a flight. Estimate its
    // horizontal downhill axis from nearby heights in the same step band.
    // A wall on a level floor has no such gradient.
    internal Vector3 Downhill(Tile tile, float climb, IReadOnlyDictionary<Vector2I, Tile> surface)
    {
        if (tile.Normal.Y is > 0 and < .97f)
            return new Vector3(tile.Normal.X, 0, tile.Normal.Z).Normalized();
        var downhill = Vector3.Zero;
        foreach (var side in Sides)
        {
            var address = tile.Address + side;
            // Use the live tread when an unsupported surface shared its
            // column. Otherwise opposite risers can cancel the slope.
            if (!surface.TryGetValue(address, out var other) || Math.Abs(other.Center.Y - tile.Center.Y) > climb)
                other = At(address, tile.Center.Y, climb);
            if (other is null) continue;
            var change = tile.Center.Y - other.Center.Y;
            if (Math.Abs(change) > .06f) downhill += Center(side) * change;
        }
        return downhill.LengthSquared() < .01f ? Vector3.Zero : downhill.Normalized();
    }

    internal Tile? Near(Vector3 position, float reach)
    {
        var address = AddressFor(position);
        var best = At(address, position.Y, reach);
        float distance = reach * reach;
        if (best is not null)
        {
            if (best.Center.DistanceSquaredTo(position) > distance) best = null;
            else distance = best.Center.DistanceSquaredTo(position);
        }
        foreach (var side in Sides)
        {
            var next = At(address + side, position.Y, reach);
            if (next is null || next.Center.DistanceSquaredTo(position) >= distance) continue;
            best = next;
            distance = next.Center.DistanceSquaredTo(position);
        }
        return best;
    }

    internal IEnumerable<Tile> Around(Vector3 focus, float radius)
    {
        if (Count * Spacing * Spacing < radius * radius * 4)
        {
            foreach (var tile in Tiles)
                if (Math.Abs(tile.Center.X - focus.X) < radius && Math.Abs(tile.Center.Z - focus.Z) < radius)
                    yield return tile;
            yield break;
        }
        int first = Mathf.CeilToInt((focus.X - radius) / (Fo1HexMath.ColumnSpacingMeters * Spacing));
        int last = Mathf.FloorToInt((focus.X + radius) / (Fo1HexMath.ColumnSpacingMeters * Spacing));
        for (int q = first; q <= last; q++)
        {
            int end = Mathf.FloorToInt((focus.Z + radius) / Spacing - q * .5f);
            for (int r = Mathf.CeilToInt((focus.Z - radius) / Spacing - q * .5f); r <= end; r++)
                if (_columns.TryGetValue(new(q, r), out var column))
                    foreach (var tile in column) yield return tile;
        }
    }

    // Expand the focus layer in both directions along connected stairs and ramps.
    // Do not show a second deck through an occupied column.
    internal void SelectSurface(Vector3 focus, float radius, float climb,
        Dictionary<Vector2I, Tile> columns, List<Tile> surface, float ceiling = float.MaxValue)
    {
        columns.Clear();
        surface.Clear();
        const float band = 1.65f;
        foreach (var tile in Around(focus, radius))
        {
            var gap = Math.Abs(tile.Center.Y - focus.Y);
            if (tile.Center.Y <= ceiling && gap < band && (!columns.TryGetValue(tile.Address, out var prior) ||
                Math.Abs(prior.Center.Y - focus.Y) > gap)) columns[tile.Address] = tile;
        }
        surface.AddRange(columns.Values);
        ExtendSurface(focus, radius, climb, columns, surface, ceiling);
    }

    internal void ExtendSurface(Vector3 focus, float radius, float climb, Dictionary<Vector2I, Tile> columns,
        List<Tile> surface, float ceiling, int changed = -1)
    {
        const float band = 1.65f;
        var first = changed < 0 ? 0 : surface.Count;
        if (changed >= 0) ExtendFrom(surface[changed]);
        for (var i = first; i < surface.Count; ++i) ExtendFrom(surface[i]);

        void ExtendFrom(Tile here)
        {
            if (Math.Abs(here.Center.Y - focus.Y) + climb < band) return;
            foreach (var side in Sides)
            {
                var address = here.Address + side;
                if (columns.ContainsKey(address)) continue;
                var next = At(address, here.Center.Y, climb);
                if (next is null || next.Center.Y > ceiling || Math.Abs(next.Center.Y - focus.Y) < band ||
                    Math.Abs(next.Center.X - focus.X) >= radius || Math.Abs(next.Center.Z - focus.Z) >= radius) continue;
                columns.Add(address, next);
                surface.Add(next);
            }
        }
    }

    // A single large navigation triangle can be a metre above a dip in
    // the collision surface. Survey the exact triangles used for LAND
    // collision, but never turn a bare terrain cell into a new route.
    internal void RefineTerrain(Vector3[] faces, float minUp, CancellationToken cancellation)
    {
        if (faces.Length % 3 != 0) throw new InvalidDataException("Incomplete terrain triangle.");
        for (var i = 0; i < faces.Length; i += 3)
        {
            if ((i & 255) == 0) cancellation.ThrowIfCancellationRequested();
            AddTriangle(faces[i], faces[i + 1], faces[i + 2], minUp, refine: true);
        }
    }

    internal void AddTriangle(Vector3 a, Vector3 b, Vector3 c, float minUp, bool refine = false)
    {
        if (!a.IsFinite() || !b.IsFinite() || !c.IsFinite() || !float.IsFinite(minUp))
            throw new InvalidDataException("Nonfinite hex support triangle.");
        var u = b - a;
        var v = c - a;
        var normal = u.Cross(v).Normalized();
        if (normal.Y < 0) normal = -normal;
        if (normal.Y < minUp || normal.Y <= 0) return;
        double det = (double)u.X * v.Z - (double)u.Z * v.X;
        if (det == 0) return;
        var lo = a.Min(b).Min(c);
        var hi = a.Max(b).Max(c);
        int first = Mathf.CeilToInt(lo.X / (Fo1HexMath.ColumnSpacingMeters * Spacing));
        int last = Mathf.FloorToInt(hi.X / (Fo1HexMath.ColumnSpacingMeters * Spacing));
        for (int q = first; q <= last; q++)
        {
            int end = Mathf.FloorToInt(hi.Z / Spacing - q * .5f);
            for (int r = Mathf.CeilToInt(lo.Z / Spacing - q * .5f); r <= end; r++)
            {
                Vector2I address = new(q, r);
                var p = Ground(address);
                double x = p.X - a.X, z = p.Z - a.Z;
                var j = (x * v.Z - z * v.X) / det;
                var k = (z * u.X - x * u.Z) / det;
                if (j < -1e-6 || k < -1e-6 || j + k > 1.000001) continue;
                p.Y = a.Y + (float)(j * u.Y + k * v.Y);
                // Retain independent bridges, platforms and cut-throughs.
                // A near-equal height already has a usable probe seed.
                if (refine && (At(address, p.Y, 1.45f) is null || At(address, p.Y, .21f) is not null)) continue;
                AddFloor(address, p, normal);
            }
        }
    }

    internal Tile? AddFloor(Vector2I address, Vector3 point, Vector3 normal)
    {
        if (!_columns.TryGetValue(address, out var column)) _columns.Add(address, column = []);
        else if (At(address, point.Y, .06f) is not null) return null;
        var tile = new Tile(address, point, normal);
        column.Add(tile);
        Count++;
        return tile;
    }

    // The AI mesh can leave holes in real floors, for example alongside
    // furniture. Only the physics thread can admit those tiles. Gather their
    // borders off-thread, irrespective of the current view or player position.
    private readonly List<Tile> _border = [];
    internal IReadOnlyList<Tile> Border => _border;
    internal void FindBorders(CancellationToken cancellation)
    {
        _border.Clear();
        foreach (var tile in Tiles)
        {
            cancellation.ThrowIfCancellationRequested();
            foreach (var side in Sides)
            {
                if (At(tile.Address + side, tile.Center.Y, Spacing) is not null) continue;
                _border.Add(tile);
                break;
            }
        }
    }

    // Consistent integer heuristic. Occupied nodes and rejected directed edges
    // are supplied by the current world; no collider or actor lives in the mesh.
    internal Tile[]? Route(Tile start, Tile end, float climb, Func<Tile, bool> occupied,
        IReadOnlySet<(Tile From, Tile To)> rejected)
    {
        if (start == end) return [];
        if (occupied(end)) return null;
        var frontier = new PriorityQueue<Tile, (int Score, int Remaining, int Order)>();
        var reached = new Dictionary<Tile, (Tile? Prior, int Cost)> { [start] = (null, 0) };
        int order = 0;
        frontier.Enqueue(start, (0, 0, order++));
        while (frontier.TryDequeue(out var here, out var priority))
        {
            var cost = reached[here].Cost;
            if (priority.Score - priority.Remaining > cost) continue;
            if (here == end)
            {
                var path = new Tile[cost];
                for (int i = cost - 1; i >= 0; i--)
                {
                    path[i] = here;
                    here = reached[here].Prior!;
                }
                return path;
            }
            foreach (var side in Sides)
            {
                if (!_columns.TryGetValue(here.Address + side, out var column)) continue;
                foreach (var next in column)
                {
                    if (Math.Abs(next.Center.Y - here.Center.Y) > climb ||
                        reached.TryGetValue(next, out var known) && known.Cost <= cost + 1 ||
                        rejected.Contains((here, next)) || occupied(next)) continue;
                    reached[next] = (here, cost + 1);
                    var left = Distance(next.Address, end.Address);
                    frontier.Enqueue(next, (cost + 1 + left, left, order++));
                }
            }
        }
        return null;
    }
}

internal sealed partial class CellNavigationGraph
{
    internal void AddHexSurfaces(NativeHexFloor floor, IReadOnlySet<string> cells,
        float unit, float minUp, CancellationToken cancel)
    {
        foreach (var mesh in _navmeshes)
        {
            cancel.ThrowIfCancellationRequested();
            if (!cells.Contains(mesh.CellFormId)) continue;
            foreach (var triangle in mesh.Triangles)
            {
                cancel.ThrowIfCancellationRequested();
                if ((triangle.Flags & 8) != 0) continue;
                Vector3 Point(int slot) => GamebryoCoordinate.ConvertVector(mesh.Vertices[triangle.VertexIndices[slot]]) * unit;
                floor.AddTriangle(Point(0), Point(1), Point(2), minUp);
            }
        }
    }
}
