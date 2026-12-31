using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A cloth is a continuous thin surface. Keep the cutouts and the
/// two sides of the original pattern, but let it hang from the cover instead
/// of extruding it as masonry. Source hexes remain authoritative for walking.</summary>
internal static class ClassicCanvasPanels
{
    internal static ArrayMesh Hang(ClassicCanvasCover roof, List<Vector2[]> loops, Func<float, Vector3> ground,
        Func<float, float, Vector2> texture, Vector3 normal, Vector3 anchor, float nominalHeight, Material surface)
    {
        var face = new Faces();
        var high = loops.Min(loop => loop.Min(p => p.Y));
        var low = loops.Max(loop => loop.Max(p => p.Y));
        var pitch = ground(0).DistanceTo(ground(1));
        if (high >= low || pitch <= 0) throw new InvalidDataException("Canvas has no cut area.");
        var columns = new Dictionary<float, (Vector3 Hem, Vector3 Tie)>();
        Vector3 At(float x, float y)
        {
            if (!columns.TryGetValue(x, out var ends))
            {
                var basePoint = ground(x);
                var tie = roof.Tie(basePoint, normal) ?? basePoint + Vector3.Up * nominalHeight;
                ends = (basePoint - Vector3.Up * .018f, tie + Vector3.Up * .011f);
                columns.Add(x, ends);
            }
            return ClassicCanvasCover.Draped(ends.Hem, ends.Tie, normal, (y - high) / (low - high)) - anchor;
        }

        // The same cuts run across consecutive strips, so pinched corners
        // reduce to a single triangle and the edges do not tear as they bend.
        const int rows = 14;
        foreach (var (left, right, above, below) in ClassicOutline.Pieces(loops, .042f / pitch))
        {
            var y = above;
            var a = At(left, y.X);
            var b = At(right, y.Y);
            for (var i = 1; i <= rows; ++i)
            {
                var z = above.Lerp(below, i / (float)rows);
                var c = At(right, z.Y);
                var d = At(left, z.X);
                var axis = (c - a).Cross(d - b);
                if (axis.LengthSquared() > 1e-16f)
                {
                    var n = axis.Normalized();
                    if (n.Dot(normal) < 0) n = -n;
                    var au = texture(left, y.X);
                    var bu = texture(right, y.Y);
                    var cu = texture(right, z.Y);
                    var du = texture(left, z.X);
                    face.Triangle(a, b, c, n, au, bu, cu);
                    face.Triangle(a, c, d, n, au, cu, du);
                }
                a = d;
                b = c;
                y = z;
            }
        }
        var mesh = NativeHold.Keep(new ArrayMesh());
        face.Close(mesh, surface);
        if (mesh.GetSurfaceCount() == 0) throw new InvalidDataException("An empty canvas was cut.");
        return mesh;
    }
}
