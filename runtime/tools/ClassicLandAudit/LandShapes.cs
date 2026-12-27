using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>The triangles of every mesh of a square, and points all over them. Each mesh is taken apart once, however often it stands there.</summary>
internal sealed class LandShapes
{
    // No two neighbouring points of a surface are farther apart than this, in metres of the scene.
    private const float Grain = .25f;
    private const int MostSteps = 400;

    private readonly Dictionary<Rid, Vector3[]> _corners = [];
    private readonly Dictionary<(Rid Mesh, float Grain), Vector3[]> _points = [];

    /// <summary>Three corners for every triangle, in the measure of the mesh.</summary>
    internal Vector3[] Corners(Mesh mesh)
    {
        if (!_corners.TryGetValue(mesh.GetRid(), out var corners)) _corners.Add(mesh.GetRid(), corners = mesh.GetFaces());
        return corners;
    }

    /// <summary>Points all over the surface of a piece, in the measure of its mesh.</summary>
    internal Vector3[] Points(LandPiece piece)
    {
        var scale = piece.At.Basis.Scale.Abs();
        var most = Math.Max(scale.X, Math.Max(scale.Y, scale.Z));
        if (most <= 0) return [];
        // Rounded to a power of two, so that things of nearly one size share their points.
        var grain = Grain / MathF.Pow(2, MathF.Ceiling(MathF.Log2(most)));
        var key = (piece.Mesh.GetRid(), grain);
        if (!_points.TryGetValue(key, out var points)) _points.Add(key, points = Spread(Corners(piece.Mesh), grain));
        return points;
    }

    private static Vector3[] Spread(Vector3[] corners, float grain)
    {
        // Index by box for reuse, but keep a real point of the surface. Rounding the position itself
        // can lift a base into the air or drive it through a roof by more than a hand.
        var points = new Dictionary<Vector3I, Vector3>();
        for (var at = 0; at + 2 < corners.Length; at += 3)
        {
            Vector3 from = corners[at], one = corners[at + 1] - from, other = corners[at + 2] - from;
            var longest = Math.Max(one.Length(), Math.Max(other.Length(), (one - other).Length()));
            var steps = Math.Clamp((int)MathF.Ceiling(longest / grain), 1, MostSteps);
            for (var along = 0; along <= steps; along++)
                for (var across = 0; across <= steps - along; across++)
                {
                    var point = from + one * along / steps + other * across / steps;
                    points.TryAdd((Vector3I)(point / grain).Round(), point);
                }
        }
        return [.. points.Values];
    }
}
