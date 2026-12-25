using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>One corner of a far shape, with all that decides how it is lit.</summary>
internal readonly record struct NativeFarCorner(Vector3 Point, Vector3 Normal, Vector4 Tangent, Vector2 Uv, Color Color);

/// <summary>
/// One surface of a thing as it looks from far off: at rest, lit by the same pictures as the thing itself, and with no more corners than can be
/// told apart from there.
/// </summary>
/// <param name="Faces">Three corners for each triangle, and again with ever fewer triangles for each step farther away.</param>
internal sealed record NativeFarShape(NativeFarCorner[] Corners, int[][] Faces, string Picture, string? Relief, Color Shine, float Cut, bool BothSides)
{
    /// <summary>How far, in metres, a shape may stray from the thing itself: about a dot of the picture where it takes over from it, and then
    /// more each time that, too, has become less than a dot.</summary>
    internal static readonly float[] Strays = [.13f, .4f, 1.3f];
    private static float Fine => Strays[0];
    internal const float DotsPerRadian = 935;

    /// <param name="nearest">How far away the shape is at the least when it is seen.</param>
    internal static NativeFarShape[] Of(FalloutNifFile model, float units, float nearest, CancellationToken cancellation)
    {
        var shapes = new List<NativeFarShape>();
        foreach (var surface in RuntimeNativeNifMeshBuilder.FarSurfaces(model, units))
        {
            cancellation.ThrowIfCancellationRequested();
            if (Simplified(surface) is { } shape) shapes.Add(shape);
        }
        // A thing is never seen larger than its own size over the nearest distance; more corners than that shows would be wasted.
        var across = Size(shapes.SelectMany(shape => shape.Corners.Select(corner => corner.Point))) * DotsPerRadian / nearest;
        float total = shapes.Sum(shape => shape.Corners.Length), allowed = 60 + across * across * .11f;
        return total <= allowed ? [.. shapes] : [.. shapes.Select(shape => shape.Clustered(Math.Max(12, shape.Corners.Length * allowed / total)))];
    }

    private static float Size(IEnumerable<Vector3> points)
    {
        Aabb? box = null;
        foreach (var point in points) box = box?.Expand(point) ?? new Aabb(point, Vector3.Zero);
        return box?.Size.Length() ?? 0;
    }

    private static NativeFarShape? Simplified(RuntimeNativeNifMeshBuilder.FarSurface surface)
    {
        if (Size(surface.Vertices.Select(point => surface.Place * point)) < Fine * 3) return null;
        var (corners, faces) = Welded(surface);
        if (faces.Length == 0) return null;
        // The simplest shapes have nothing to spare.
        return new NativeFarShape(corners, faces.Length > 36 ? Thinned(corners, faces) : Array.ConvertAll(Strays, _ => faces), surface.Picture, surface.Relief, surface.Shine, surface.Cut, surface.BothSides).WithoutSpares();
    }

    // Corners that only differ in how they catch the light are one corner from here.
    private static (NativeFarCorner[] Corners, int[] Faces) Welded(RuntimeNativeNifMeshBuilder.FarSurface surface)
    {
        var turn = surface.Place.Basis.Orthonormalized();
        var places = new Dictionary<(Vector3I, Vector2I), int>(); var names = new int[surface.Vertices.Length];
        var corners = new List<NativeFarCorner>(); var normals = new List<Vector3>();
        for (var at = 0; at < names.Length; at++)
        {
            var (point, uv, normal) = (surface.Place * surface.Vertices[at], surface.Uv[at], turn * surface.Normals[at]);
            if (!places.TryGetValue(((Vector3I)(point * 200).Round(), (Vector2I)(uv * 64).Round()), out names[at]))
            {
                places.Add(((Vector3I)(point * 200).Round(), (Vector2I)(uv * 64).Round()), names[at] = corners.Count);
                corners.Add(new(point, normal, TangentAt(at), uv, surface.Colors?[at] ?? Colors.White)); normals.Add(Vector3.Zero);
            }
            normals[names[at]] += normal;
        }
        for (var at = 0; at < corners.Count; at++)
            if (normals[at].LengthSquared() > 1e-4f) corners[at] = corners[at] with { Normal = normals[at].Normalized() };
        return ([.. corners], Joined(surface.Indices, names));

        Vector4 TangentAt(int corner)
        {
            if (surface.Tangents is not { } all) return new(1, 0, 0, 1);
            var along = turn * new Vector3(all[corner * 4], all[corner * 4 + 1], all[corner * 4 + 2]);
            return new(along.X, along.Y, along.Z, all[corner * 4 + 3]);
        }
    }

    private static int[][] Thinned(NativeFarCorner[] corners, int[] faces)
    {
        using var whole = new ImporterMesh(); using var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = Array.ConvertAll(corners, corner => corner.Point);
        arrays[(int)Mesh.ArrayType.Normal] = Array.ConvertAll(corners, corner => corner.Normal);
        arrays[(int)Mesh.ArrayType.TexUV] = Array.ConvertAll(corners, corner => corner.Uv);
        arrays[(int)Mesh.ArrayType.Index] = faces;
        whole.AddSurface(Mesh.PrimitiveType.Triangles, arrays);
        whole.GenerateLods(180, 180, []);
        return Array.ConvertAll(Strays, most =>
        {
            var fewest = Enumerable.Range(0, whole.GetSurfaceLodCount(0)).LastOrDefault(level => whole.GetSurfaceLodSize(0, level) <= most, -1);
            return fewest < 0 ? faces : whole.GetSurfaceLodIndices(0, fewest);
        });
    }

    /// <summary>Joins corners that lie close together, in ever larger cells, until few enough are left or the thing would start to thin out.</summary>
    private NativeFarShape Clustered(float most)
    {
        var best = this;
        for (var cell = Fine; cell < Fine * 12 && best.Corners.Length > most && Merged(cell) is { } merged; cell *= 1.4f) best = merged;
        return best;
    }

    /// <summary>One corner for all that lie in the same cell and face the same way, or nothing if too little of the thing would be left.</summary>
    private NativeFarShape? Merged(float cell)
    {
        var cells = new Dictionary<(Vector3I, int), int>(); var names = new int[Corners.Length]; var kept = new List<NativeFarCorner>();
        for (var at = 0; at < names.Length; at++)
        {
            var key = ((Vector3I)(Corners[at].Point / cell).Floor(), Side(Corners[at].Normal));
            if (!cells.TryGetValue(key, out names[at])) { cells.Add(key, names[at] = kept.Count); kept.Add(Corners[at]); }
        }
        var merged = this with { Corners = [.. kept], Faces = Array.ConvertAll(Faces, faces => Joined(faces, names)) };
        return Area(merged.Corners, merged.Faces[0]) < Area(Corners, Faces[0]) * .72f ? null : merged.WithoutSpares();
    }

    /// <summary>The shape for one step farther away, and only for that.</summary>
    internal NativeFarShape At(int step)
    {
        var thinned = (this with { Faces = [Faces[step]] }).WithoutSpares();
        // What cannot be thinned out, such as rubble in many pieces, may still have corners that nobody can tell apart from there.
        return step != 0 && thinned.Merged(Strays[step] * .6f) is { } merged && merged.Corners.Length < thinned.Corners.Length ? merged : thinned;
    }

    // Which of the six sides of a box something faces most.
    private static int Side(Vector3 normal)
    {
        var axis = (int)normal.Abs().MaxAxisIndex();
        return axis * 2 + (normal[axis] > 0 ? 0 : 1);
    }

    private static float Area(NativeFarCorner[] corners, int[] faces)
    {
        var sum = 0f;
        for (var at = 0; at < faces.Length; at += 3)
        {
            var from = corners[faces[at]].Point;
            sum += (corners[faces[at + 1]].Point - from).Cross(corners[faces[at + 2]].Point - from).Length();
        }
        return sum;
    }

    /// <summary>The faces once their corners go by other names. What has shrunk to nothing or is there already is left out.</summary>
    private static int[] Joined(int[] faces, int[] names)
    {
        var joined = new List<int>(faces.Length); var known = new HashSet<(int, int, int)>();
        for (var at = 0; at < faces.Length; at += 3)
        {
            int a = names[faces[at]], b = names[faces[at + 1]], c = names[faces[at + 2]];
            if (a == b || b == c || c == a) continue;
            if (known.Add(a < b && a < c ? (a, b, c) : b < c ? (b, c, a) : (c, a, b))) joined.AddRange([a, b, c]);
        }
        return [.. joined];
    }

    /// <summary>The same shape without the corners that no face uses.</summary>
    private NativeFarShape WithoutSpares()
    {
        var names = new Dictionary<int, int>(); var kept = new List<NativeFarCorner>();
        int Name(int corner)
        {
            if (names.TryGetValue(corner, out var name)) return name;
            names.Add(corner, name = kept.Count); kept.Add(Corners[corner]);
            return name;
        }
        var faces = Array.ConvertAll(Faces, step => Array.ConvertAll(step, Name));
        return this with { Corners = [.. kept], Faces = faces };
    }
}
