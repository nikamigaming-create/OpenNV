namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Find the closest authored terrain sample on a sparse map's bounding rectangle.</summary>
internal sealed class TacticsPerimeter
{
    private readonly (int X, int Z)[] _edge;
    private readonly int _left, _right, _top, _bottom;

    internal TacticsPerimeter(IEnumerable<(int X, int Z)> samples)
    {
        // On a vertical edge, only the extreme X of each row can win.
        // For horizontal edges the same is true of Z in each column.
        var columns = new Dictionary<int, (int Min, int Max)>();
        var rows = new Dictionary<int, (int Min, int Max)>();
        static void Include(Dictionary<int, (int Min, int Max)> spans, int index, int value)
        {
            spans[index] = spans.TryGetValue(index, out var span)
                ? (Math.Min(span.Min, value), Math.Max(span.Max, value)) : (value, value);
        }
        foreach (var (x, z) in samples)
        {
            Include(columns, x, z);
            Include(rows, z, x);
        }
        if (columns.Count == 0) throw new InvalidDataException("No terrain samples on this map.");
        (_left, _right, _top, _bottom) = (columns.Keys.Min(), columns.Keys.Max(), rows.Keys.Min(), rows.Keys.Max());
        HashSet<(int X, int Z)> keys = [];
        foreach (var (x, span) in columns) { keys.Add((x, span.Min)); keys.Add((x, span.Max)); }
        foreach (var (z, span) in rows) { keys.Add((span.Min, z)); keys.Add((span.Max, z)); }
        _edge = [.. keys.Order()];
    }

    internal (int X, int Z) Closest(int x, int z)
    {
        if (x > _left && x < _right && z > _top && z < _bottom)
            throw new ArgumentOutOfRangeException(nameof(x), "Perimeter lookup inside the terrain.");
        var best = long.MaxValue;
        var chosen = _edge[0];
        foreach (var candidate in _edge)
        {
            var dx = (long)candidate.X - x;
            var dz = (long)candidate.Z - z;
            var distance = dx * dx + dz * dz;
            if (distance >= best) continue;
            best = distance;
            chosen = candidate;
        }
        return chosen;
    }
}
