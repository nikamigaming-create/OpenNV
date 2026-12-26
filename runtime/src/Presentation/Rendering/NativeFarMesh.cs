using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>Puts all surfaces of a far thing into one mesh, so that it is drawn in one go for each kind of paint, however many pictures it has.</summary>
internal static class NativeFarMesh
{
    /// <summary>A surface with the places of its pictures in their stacks. There is none at nought.</summary>
    internal readonly record struct Part(RuntimeNativeNifMeshBuilder.FarSurface Surface, int Picture, int Relief, int Glow, int Mirror, int Mask);

    /// <summary>The strongest that anything mirrors.</summary>
    internal const float StrongestMirror = 8;

    /// <summary>The strongest light of its own that a surface can have. How strong it is is kept as a share of that.</summary>
    internal const float StrongestLight = 16;
    private const Mesh.ArrayFormat Format = Mesh.ArrayFormat.FlagCompressAttributes | (Mesh.ArrayFormat)(
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom0Shift |
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom1Shift |
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom2Shift |
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom3Shift);

    /// <param name="grown">It is a plant or a rock. Of those there are so many that their unseen detail costs more than all the rest; what people built stays whole.</param>
    internal static ArrayMesh Of(IReadOnlyList<Part> parts, Func<FarPaint, Material> paint, bool grown)
    {
        var mesh = NativeHold.Keep(new ArrayMesh());
        foreach (var kind in parts.ToLookup(part => paint(part.Surface.Look.Paint)).OrderBy(kind => kind.First().Surface.Look.Paint))
        {
            using var arrays = Arrays([.. kind]);
            using var coarser = grown ? NativeUnseenDetail.Of(arrays) : null;
            mesh.AddTriangles(arrays, Format, coarser: coarser);
            mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, kind.Key);
        }
        // The corners of what turns are all in its middle until it is drawn.
        if (parts.Any(part => part.Surface.Turning is not null))
            mesh.CustomAabb = mesh.GetAabb().Grow(parts.Max(part => part.Surface.Turning is { } turning ? Beside(part.Surface, turning).Max(at => at.Length()) : 0));
        return mesh;
    }

    private static Godot.Collections.Array Arrays(Part[] parts)
    {
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = parts.SelectMany(part => Placed(part.Surface)).ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = parts.SelectMany(part => Turned(part.Surface, part.Surface.Normals)).ToArray();
        arrays[(int)Mesh.ArrayType.Tangent] = parts.SelectMany(part => Tangents(part.Surface)).ToArray();
        arrays[(int)Mesh.ArrayType.TexUV] = parts.SelectMany(part => part.Surface.Uv).ToArray();
        arrays[(int)Mesh.ArrayType.Color] = parts.SelectMany(part => Painted(part.Surface)).ToArray();
        arrays[(int)Mesh.ArrayType.Custom0] = ForEachCorner((part, look) => [.. Place(part.Picture), Share(look.Cut), Marks(look.BothSides, look.Follows)]);
        arrays[(int)Mesh.ArrayType.TexUV2] = parts.SelectMany(part => part.Surface.Turning is { } turning ? Beside(part.Surface, turning) : Enumerable.Repeat(Mirrored(part), part.Surface.Vertices.Length)).ToArray();
        // A veil has no relief and no glow, so it says there which kind of veil it is and how it turns.
        arrays[(int)Mesh.ArrayType.Custom1] = ForEachCorner((part, look) => [.. Place(look.Veils ? look.Paint - FarPaint.Over : part.Relief, look.Lying), .. Place(part.Surface.Turning is { } turning ? turning.Way + 1 : part.Glow, look.Bright)]);
        arrays[(int)Mesh.ArrayType.Custom2] = ForEachCorner((_, look) => !look.Veils
            ? [Share(look.Shine.R), Share(look.Shine.G), Share(look.Shine.B), Share(look.Shine.A)]
            : [Share(look.Falloff.X), Share(look.Falloff.Y), Share(look.Falloff.Z), Share(look.Falloff.W)]);
        arrays[(int)Mesh.ArrayType.Custom3] = ForEachCorner((_, look) => Light(look));
        arrays[(int)Mesh.ArrayType.Index] = Faces(parts);
        return NativeHold.Keep(arrays);

        byte[] ForEachCorner(Func<Part, NativeNifFarLook, byte[]> look) =>
            [.. parts.SelectMany(part => Enumerable.Repeat(look(part, part.Surface.Look), part.Surface.Vertices.Length).SelectMany(bytes => bytes))];
    }

    private static IEnumerable<Vector3> Placed(RuntimeNativeNifMeshBuilder.FarSurface surface) => surface.Turning is { } turning
        ? Enumerable.Repeat(turning.Middle.Origin, surface.Vertices.Length) : surface.Vertices.Select(point => surface.Place * point);

    // How far to the right of its middle and above it each corner of something lies that turns to whoever looks at it.
    private static IEnumerable<Vector2> Beside(RuntimeNativeNifMeshBuilder.FarSurface surface, RuntimeNativeNifMeshBuilder.FarTurning turning) =>
        surface.Vertices.Select(point => surface.Place * point * turning.Middle.Basis.X.Length()).Select(point => new Vector2(point.X, -point.Z));

    private static IEnumerable<Vector3> Turned(RuntimeNativeNifMeshBuilder.FarSurface surface, IEnumerable<Vector3> directions)
    {
        var turn = surface.Place.Basis.Orthonormalized();
        return directions.Select(direction => turn * direction);
    }

    private static IEnumerable<float> Tangents(RuntimeNativeNifMeshBuilder.FarSurface surface) => surface.Tangents is not { } all
        ? Enumerable.Repeat(new float[] { 1, 0, 0, 1 }, surface.Vertices.Length).SelectMany(one => one)
        : Turned(surface, all.Chunk(4).Select(four => new Vector3(four[0], four[1], four[2]))).Zip(all.Chunk(4), (along, four) => new[] { along.X, along.Y, along.Z, four[3] }).SelectMany(one => one);

    private static IEnumerable<Color> Painted(RuntimeNativeNifMeshBuilder.FarSurface surface) =>
        (surface.Colors ?? Enumerable.Repeat(Colors.White, surface.Vertices.Length)).Select(color => color with { A = color.A * surface.Look.Emits.A });

    /// <summary>What keeps the sun away: whatever neither lies on something else nor can be seen through. Wire and leaves let about half of it through: every other triangle of them stands in its way.</summary>
    internal static (Vector3[] Points, int[] Corners) Shade(IEnumerable<Part> parts)
    {
        var solid = parts.Where(part => part.Surface.Look is { Lying: false, Paint: FarPaint.Solid or FarPaint.Leaves }).ToArray();
        return ([.. solid.SelectMany(part => Placed(part.Surface))], Faces(solid, thinned: true));
    }

    private static int[] Faces(IReadOnlyList<Part> parts, bool thinned = false)
    {
        var faces = new List<int>();
        var first = 0;
        foreach (var surface in parts.Select(part => part.Surface))
        {
            var step = thinned && surface.Look.Cut != 0 ? 6 : 3;
            for (var at = 0; at < surface.Indices.Length; at += step) faces.AddRange([first + surface.Indices[at], first + surface.Indices[at + 1], first + surface.Indices[at + 2]]);
            first += surface.Vertices.Length;
        }
        return [.. faces];
    }

    // A stack never holds so many pictures that the highest bit of a place would be needed for it.
    private static byte[] Place(int picture, bool mark = false) => [(byte)picture, (byte)(picture >> 8 | (mark ? 128 : 0))];

    // The colour, and the root of how strong it is, which leaves enough steps for faint light.
    private static byte[] Light(NativeNifFarLook look) =>
        [Share(look.Emits.R), Share(look.Emits.G), Share(look.Emits.B), Share(MathF.Sqrt(Math.Max(0, look.Strength) / StrongestLight))];

    // Where the picture of its mask is, then where that of its surroundings is, with how strongly it mirrors them behind the point. Less than nought: they fade with the light.
    private static Vector2 Mirrored(Part part) => part.Mirror == 0 || part.Surface.Look.Mirror is not { } mirror ? Vector2.Zero :
        new(part.Mask, (part.Mirror + Math.Clamp(mirror.Strength / StrongestMirror, 0, .99f)) * (mirror.Lit ? -1 : 1));

    // Two marks in one number, as a third and two thirds.
    private static byte Marks(bool one, bool two) => (byte)((one ? 85 : 0) + (two ? 170 : 0));

    private static byte Share(float value) => (byte)MathF.Round(Math.Clamp(value, 0, 1) * byte.MaxValue);
}
