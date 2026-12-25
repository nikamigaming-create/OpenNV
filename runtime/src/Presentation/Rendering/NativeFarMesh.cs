using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>Puts all surfaces of a far thing into one mesh, so that it is drawn in one go however many pictures it has. What can be seen through follows in a second go.</summary>
internal static class NativeFarMesh
{
    /// <summary>A surface with the places of its pictures in their stacks. There is none at nought.</summary>
    internal readonly record struct Part(NativeFarShape Shape, int Picture, int Relief, int Glow);

    /// <summary>What solid surfaces are painted with, and what those are that can be seen through.</summary>
    internal readonly record struct Paint(Material Solid, Material Veil);

    /// <summary>The strongest light of its own that a surface can have. How strong it is is kept as a share of that.</summary>
    internal const float StrongestLight = 16;
    private const Mesh.ArrayFormat Format = Mesh.ArrayFormat.FlagCompressAttributes | (Mesh.ArrayFormat)(
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom0Shift |
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom1Shift |
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom2Shift |
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom3Shift);

    internal static ArrayMesh Of(IReadOnlyList<Part> parts, Paint paint)
    {
        var mesh = NativeHold.Keep(new ArrayMesh());
        foreach (var kind in parts.ToLookup(part => part.Shape.Look.Veil != FarVeil.None).OrderBy(kind => kind.Key))
        {
            using var arrays = Arrays([.. kind]);
            mesh.AddTriangles(arrays, Format);
            mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, kind.Key ? paint.Veil : paint.Solid);
        }
        return mesh;
    }

    private static Godot.Collections.Array Arrays(Part[] parts)
    {
        var corners = parts.SelectMany(part => part.Shape.Corners).ToArray();
        var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = Array.ConvertAll(corners, corner => corner.Point);
        arrays[(int)Mesh.ArrayType.Normal] = Array.ConvertAll(corners, corner => corner.Normal);
        arrays[(int)Mesh.ArrayType.Tangent] = corners.SelectMany(corner => new[] { corner.Tangent.X, corner.Tangent.Y, corner.Tangent.Z, corner.Tangent.W }).ToArray();
        arrays[(int)Mesh.ArrayType.TexUV] = Array.ConvertAll(corners, corner => corner.Uv);
        arrays[(int)Mesh.ArrayType.Color] = Array.ConvertAll(corners, corner => corner.Color);
        arrays[(int)Mesh.ArrayType.Custom0] = ForEachCorner((part, look) => [.. Place(part.Picture), Share(look.Cut), Marks(look.BothSides, look.Follows)]);
        // A veil has no relief, so it says there whether it only adds light.
        arrays[(int)Mesh.ArrayType.Custom1] = ForEachCorner((part, look) => [.. Place(look.Veil == FarVeil.Added ? 1 : part.Relief, look.Lying), .. Place(part.Glow, look.Bright)]);
        arrays[(int)Mesh.ArrayType.Custom2] = ForEachCorner((_, look) => look.Veil == FarVeil.None
            ? [Share(look.Shine.R), Share(look.Shine.G), Share(look.Shine.B), Share(look.Shine.A)]
            : [Share(look.Falloff.X), Share(look.Falloff.Y), Share(look.Falloff.Z), Share(look.Falloff.W)]);
        arrays[(int)Mesh.ArrayType.Custom3] = ForEachCorner((_, look) => Light(look));
        arrays[(int)Mesh.ArrayType.Index] = Faces(parts, _ => true);
        return NativeHold.Keep(arrays);

        byte[] ForEachCorner(Func<Part, NativeNifFarLook, byte[]> look) =>
            [.. parts.SelectMany(part => Enumerable.Repeat(look(part, part.Shape.Look), part.Shape.Corners.Length).SelectMany(bytes => bytes))];
    }

    /// <summary>What keeps the sun away: whatever neither lies on something else nor can be seen through. Wire and leaves let about half of it through: every other triangle of them stands in its way.</summary>
    internal static (Vector3[] Points, int[] Corners) Shade(IEnumerable<Part> parts)
    {
        var solid = parts.Where(part => part.Shape.Look is { Lying: false, Veil: FarVeil.None }).ToArray();
        return ([.. solid.SelectMany(part => part.Shape.Corners).Select(corner => corner.Point)], Faces(solid, face => face % 2 == 0));
    }

    private static int[] Faces(IReadOnlyList<Part> parts, Func<int, bool> ofLeaves)
    {
        var faces = new List<int>(); var first = 0;
        foreach (var shape in parts.Select(part => part.Shape))
        {
            var own = shape.Faces[0];
            for (var at = 0; at < own.Length; at += 3)
                if (shape.Look.Cut == 0 || ofLeaves(at / 3)) faces.AddRange([first + own[at], first + own[at + 1], first + own[at + 2]]);
            first += shape.Corners.Length;
        }
        return [.. faces];
    }

    // A stack never holds so many pictures that the highest bit of a place would be needed for it.
    private static byte[] Place(int picture, bool mark = false) => [(byte)picture, (byte)(picture >> 8 | (mark ? 128 : 0))];

    // The colour, and the root of how strong it is, which leaves enough steps for faint light.
    private static byte[] Light(NativeNifFarLook look) =>
        [Share(look.Emits.R), Share(look.Emits.G), Share(look.Emits.B), Share(MathF.Sqrt(Math.Max(0, look.Strength) / StrongestLight))];

    // Two marks in one number, as a third and two thirds.
    private static byte Marks(bool one, bool two) => (byte)((one ? 85 : 0) + (two ? 170 : 0));

    private static byte Share(float value) => (byte)MathF.Round(Math.Clamp(value, 0, 1) * byte.MaxValue);
}
