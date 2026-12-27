using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The underside of the actual canopy. Keep the same diagonal as
/// the roof triangles so that the fastening points follow the rendered folds.
/// Coordinates are metres in map space. Dropping a roof for the camera must
/// have no influence on this fit.</summary>
internal sealed class ClassicCanvasCover
{
    private readonly record struct Triangle(Vector3 A, Vector3 B, Vector3 C);
    private readonly Dictionary<Vector2I, List<Triangle>> _here = [];
    private static Vector2 Flat(Vector3 v) => new(v.X, v.Z);
    private static Vector2I Cell(Vector2 v) => (Vector2I)v.Floor();

    internal void Add(Vector3 a, Vector3 b, Vector3 c)
    {
        var area = (Flat(b) - Flat(a)).Cross(Flat(c) - Flat(a));
        if (Math.Abs(area) < 1e-9f) return;
        var low = Cell(Flat(a).Min(Flat(b)).Min(Flat(c)));
        var high = Cell(Flat(a).Max(Flat(b)).Max(Flat(c)));
        for (int x = low.X; x <= high.X; x++)
            for (int y = low.Y; y <= high.Y; y++)
            {
                if (!_here.TryGetValue(new(x, y), out var list)) _here.Add(new(x, y), list = []);
                list.Add(new(a, b, c));
            }
    }

    internal float? Under(Vector2 at)
    {
        if (!_here.TryGetValue(Cell(at), out var here)) return null;
        var roof = float.PositiveInfinity;
        foreach (var (a, b, c) in here)
        {
            var x = Flat(b) - Flat(a);
            var y = Flat(c) - Flat(a);
            var d = at - Flat(a);
            var area = x.Cross(y);
            var u = d.Cross(y) / area;
            var v = x.Cross(d) / area;
            if (u < -.00005f || v < -.00005f || u + v > 1.00005f) continue;
            roof = Math.Min(roof, a.Y + u * (b.Y - a.Y) + v * (c.Y - a.Y));
        }
        return float.IsFinite(roof) ? roof : null;
    }

    // A skirt can lean in to its tie. Search across the panel, never down
    // the length of it, so a corner cannot collapse several folds to a point.
    internal Vector3? Tie(Vector3 foot, Vector3 normal)
    {
        var basePoint = Flat(foot);
        if (Under(basePoint) is { } height) return new(foot.X, height, foot.Z);
        for (int i = 1; i <= 24; i++)
            for (int side = -1; side <= 1; side += 2)
            {
                var step = Flat(normal) * (.05f * side);
                var point = basePoint + step * i;
                if (Under(point) is not { } y) continue;
                if (Under(point + step) is { } inside)
                {
                    point += step;
                    y = inside;
                }
                return new(point.X, y, point.Y);
            }
        return null;
    }

    // Fullness grows towards the loose hem. The same world position always
    // gets the same crease, even at a cut between two source pictures.
    internal static Vector3 Draped(Vector3 foot, Vector3 tie, Vector3 normal, float down)
    {
        var along = foot.X + foot.Z;
        var crease = .023f * MathF.Sin(15.7f * along + .7f * down) +
            .009f * MathF.Sin(28.8f * along - 1.15f * down) +
            .041f * MathF.Sin(3.65f * along + 1.9f * down);
        var lean = MathF.Sin(MathF.PI * down);
        return tie.Lerp(foot, down) + normal * (crease * (.68f * down + .62f * lean) + .043f * lean);
    }
}
