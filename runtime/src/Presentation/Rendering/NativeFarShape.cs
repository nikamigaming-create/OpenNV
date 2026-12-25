using OpenNV.Runtime.SceneGraph;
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
internal sealed record NativeFarShape(NativeFarCorner[] Corners, int[][] Faces, NativeNifFarLook Look)
{
    /// <summary>How far, in metres, a shape may stray from the thing itself: about a dot of the picture where it takes over from it, and then
    /// more each time that, too, has become less than a dot.</summary>
    internal static readonly float[] Strays = [.07f, .3f, 1.2f];
    private static float Fine => Strays[0];
    // Light and dark painted on a surface count like hollows of this depth, or a flat wall would lose them.
    private const float PaintedDepth = 2;
    // The bars of a fence are thinner than a dot each, but together they can be seen. So this share of the surface has to stay.
    private const float Kept = .85f;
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

    /// <summary>From one corner of the box around some points to the opposite one.</summary>
    internal static float Size(IEnumerable<Vector3> points)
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
        return new NativeFarShape(corners, faces.Length > 36 ? Thinned(corners, faces) : Array.ConvertAll(Strays, _ => faces), surface.Look).WithoutSpares();
    }

    // Corners that catch the light nearly alike are one corner from here. Those on either side of an edge stay two, or the edge would look round.
    private static (NativeFarCorner[] Corners, int[] Faces) Welded(RuntimeNativeNifMeshBuilder.FarSurface surface)
    {
        var turn = surface.Place.Basis.Orthonormalized();
        var places = new Dictionary<(Vector3I, Vector2I, int), int>(); var names = new int[surface.Vertices.Length];
        var corners = new List<NativeFarCorner>(); var normals = new List<Vector3>();
        for (var at = 0; at < names.Length; at++)
        {
            var (point, uv, normal) = (surface.Place * surface.Vertices[at], surface.Uv[at], turn * surface.Normals[at]);
            var place = ((Vector3I)(point * 200).Round(), (Vector2I)(uv * 64).Round(), Side(normal));
            if (!places.TryGetValue(place, out names[at]))
            {
                places.Add(place, names[at] = corners.Count);
                corners.Add(new(point, normal, TangentAt(at), uv, Painted(at))); normals.Add(Vector3.Zero);
            }
            normals[names[at]] += normal;
        }
        for (var at = 0; at < corners.Count; at++)
            if (normals[at].LengthSquared() > 1e-4f) corners[at] = corners[at] with { Normal = normals[at].Normalized() };
        return ([.. corners], Joined(surface.Indices, names));

        Color Painted(int corner)
        {
            var color = surface.Colors?[corner] ?? Colors.White;
            return color with { A = color.A * surface.Look.Emits.A };
        }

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
        arrays[(int)Mesh.ArrayType.Vertex] = Array.ConvertAll(corners, corner => corner.Point - corner.Normal * (1 - corner.Color.Luminance * corner.Color.A) * PaintedDepth);
        arrays[(int)Mesh.ArrayType.Normal] = Array.ConvertAll(corners, corner => corner.Normal);
        arrays[(int)Mesh.ArrayType.TexUV] = Array.ConvertAll(corners, corner => corner.Uv);
        arrays[(int)Mesh.ArrayType.Index] = faces;
        whole.AddTriangles(arrays);
        using var bones = new Godot.Collections.Array(); whole.GenerateLods(180, 180, bones);
        var least = Area(corners, faces) * Kept;
        var simpler = Enumerable.Range(0, whole.GetSurfaceLodCount(0)).Select(level => (Stray: whole.GetSurfaceLodSize(0, level), Faces: whole.GetSurfaceLodIndices(0, level)))
            .TakeWhile(level => Area(corners, level.Faces) >= least).ToArray();
        return Array.ConvertAll(Strays, most => simpler.LastOrDefault(level => level.Stray <= most, (0, faces)).Faces);
    }

    /// <summary>Joins corners that lie close together, in ever larger cells, until few enough are left or the thing would start to thin out.</summary>
    private NativeFarShape Clustered(float most)
    {
        var best = this;
        for (var cell = Fine; cell < Strays[^1] && best.Corners.Length > most && Merged(cell) is { } merged; cell *= 1.4f) best = merged;
        return best;
    }

    /// <summary>
    /// One corner for all that lie in the same cell and face the same way, or nothing if too little of the thing would be left. It is painted
    /// like the faces around it on the whole, so a wall with a dark rim does not turn dark.
    /// </summary>
    private NativeFarShape? Merged(float cell)
    {
        var cells = new Dictionary<(Vector3I, int), int>(); var names = new int[Corners.Length]; var kept = new List<NativeFarCorner>(); var paint = new List<Color>(); var weights = new List<float>();
        var around = AreaAround();
        for (var at = 0; at < names.Length; at++)
        {
            var key = ((Vector3I)(Corners[at].Point / cell).Floor(), Side(Corners[at].Normal));
            if (!cells.TryGetValue(key, out names[at])) { cells.Add(key, names[at] = kept.Count); kept.Add(Corners[at]); paint.Add(new Color(0, 0, 0, 0)); weights.Add(0); }
            paint[names[at]] += Corners[at].Color * around[at]; weights[names[at]] += around[at];
        }
        for (var at = 0; at < kept.Count; at++) if (weights[at] > 0) kept[at] = kept[at] with { Color = paint[at] / weights[at] };
        var merged = this with { Corners = [.. kept], Faces = Array.ConvertAll(Faces, faces => Joined(faces, names)) };
        return Area(merged.Corners, merged.Faces[0]) < Area(Corners, Faces[0]) * Kept ? null : merged.WithoutSpares();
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
        for (var at = 0; at < faces.Length; at += 3) sum += Area(corners, faces, at);
        return sum;
    }

    // Twice that of the face, which is as good for comparing.
    private static float Area(NativeFarCorner[] corners, int[] faces, int at)
    {
        var from = corners[faces[at]].Point;
        return (corners[faces[at + 1]].Point - from).Cross(corners[faces[at + 2]].Point - from).Length();
    }

    /// <summary>For each corner, how large the faces around it are together.</summary>
    private float[] AreaAround()
    {
        var around = new float[Corners.Length]; var faces = Faces[0];
        for (var at = 0; at < faces.Length; at += 3)
        {
            var area = Area(Corners, faces, at);
            around[faces[at]] += area; around[faces[at + 1]] += area; around[faces[at + 2]] += area;
        }
        return around;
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
