using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Fixed foundations exist before the roads. Roadside assemblies follow the selected path later.</summary>
internal sealed class ClassicStreetLots
{
    internal const int Step = 5;
    private const float Lane = 3.4f;
    private readonly ushort[] _closed;
    private readonly ClassicFootprint[] _lots;

    internal ClassicStreetLots(int width, int height, ClassicSiteRecipe[] sites, IReadOnlyDictionary<string, ClassicFoundation>? plans)
    {
        // The later grading pass uses the same survey marks, rotation and scale.
        _lots = plans == null ? [] : [.. sites.Where(r => r is { At.Length: 2, Between: null, Follow: false })
            .SelectMany(r => new ClassicCountrySite(r, new(r.At![0], r.At[1]), Mathf.DegToRad(r.Turn), 0).Measure(plans))];
        int columns = width / Step, rows = height / Step;
        _closed = new ushort[columns * rows];
        foreach (var lot in _lots)
        {
            var centre = ClassicCountryMap.Map(lot.Centre) / Step;
            var reach = (lot.Half.Length() + Lane * 2) / (Step * ClassicCountryMap.Metres) + 2;
            for (var y = Math.Max(0, (int)(centre.Y - reach)); y < rows && y <= centre.Y + reach; y++)
                for (var x = Math.Max(0, (int)(centre.X - reach)); x < columns && x <= centre.X + reach; x++)
                {
                    var at = y * columns + x;
                    var start = new Vector2(x * Step + Step / 2, y * Step + Step / 2);
                    for (var v = 0; v <= 1; v++)
                        for (var u = v == 0 ? 1 : -1; u <= 1; u++)
                        {
                            if (x + u < 0 || x + u >= columns || y + v >= rows) continue;
                            var end = start + new Vector2(u, v) * Step;
                            if (!Crosses(lot, ClassicCountryMap.Ground(start), ClassicCountryMap.Ground(end))) continue;
                            _closed[at] |= Bit(u, v);
                            _closed[at + v * columns + u] |= Bit(-u, -v);
                        }
                }
        }
    }

    internal bool Shut(int node, int u, int v) => (_closed[node] & Bit(u, v)) != 0;
    private static ushort Bit(int u, int v) => (ushort)(1 << (4 + v * 3 + u));

    internal bool Clear(IReadOnlyList<Vector2> path)
    {
        for (var i = 1; i < path.Count; i++)
        {
            var start = ClassicCountryMap.Ground(path[i - 1]);
            var end = ClassicCountryMap.Ground(path[i]);
            foreach (var lot in _lots)
                if (Crosses(lot, start, end)) return false;
        }
        return true;
    }

    // Clip the full segment, including a diagonal that cuts a corner between
    // two clear sample points. Work in each foundation's local horizontal axes.
    internal static bool Crosses(ClassicFootprint lot, Vector2 start, Vector2 end)
    {
        var a = start - lot.Centre;
        var delta = end - start;
        float lo = 0, hi = 1;
        return Slab(lot.Across, lot.Half.X + Lane) && Slab(lot.Along, lot.Half.Y + Lane);

        bool Slab(Vector2 axis, float extent)
        {
            var p = a.Dot(axis);
            var d = delta.Dot(axis);
            if (Math.Abs(d) < .00001f) return Math.Abs(p) <= extent;
            float left = (-extent - p) / d, right = (extent - p) / d;
            lo = Math.Max(lo, Math.Min(left, right));
            hi = Math.Min(hi, Math.Max(left, right));
            return lo <= hi;
        }
    }
}
