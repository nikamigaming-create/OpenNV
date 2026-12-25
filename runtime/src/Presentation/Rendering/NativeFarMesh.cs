using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>Puts all surfaces of a far thing into one mesh, so that it is drawn in one go however many pictures it has.</summary>
internal static class NativeFarMesh
{
    /// <summary>A surface with the places of its picture and its relief in the stack. There is no relief at nought.</summary>
    internal readonly record struct Part(NativeFarShape Shape, int Picture, int Relief);

    private const Mesh.ArrayFormat Format = Mesh.ArrayFormat.FlagCompressAttributes | (Mesh.ArrayFormat)(
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom0Shift |
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom1Shift |
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom2Shift);

    internal static ArrayMesh Of(IReadOnlyList<Part> parts)
    {
        var corners = parts.SelectMany(part => part.Shape.Corners).ToArray();
        using var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = Array.ConvertAll(corners, corner => corner.Point);
        arrays[(int)Mesh.ArrayType.Normal] = Array.ConvertAll(corners, corner => corner.Normal);
        arrays[(int)Mesh.ArrayType.Tangent] = corners.SelectMany(corner => new[] { corner.Tangent.X, corner.Tangent.Y, corner.Tangent.Z, corner.Tangent.W }).ToArray();
        arrays[(int)Mesh.ArrayType.TexUV] = Array.ConvertAll(corners, corner => corner.Uv);
        arrays[(int)Mesh.ArrayType.Color] = Array.ConvertAll(corners, corner => corner.Color);
        arrays[(int)Mesh.ArrayType.Custom0] = ForEachCorner(part => [(byte)part.Picture, (byte)(part.Picture >> 8), Share(part.Shape.Cut), Share(part.Shape.BothSides ? 1 : 0)]);
        arrays[(int)Mesh.ArrayType.Custom1] = ForEachCorner(part => [(byte)part.Relief, (byte)(part.Relief >> 8), 0, 0]);
        arrays[(int)Mesh.ArrayType.Custom2] = ForEachCorner(part => [Share(part.Shape.Shine.R), Share(part.Shape.Shine.G), Share(part.Shape.Shine.B), Share(part.Shape.Shine.A)]);
        arrays[(int)Mesh.ArrayType.Index] = Faces(parts, _ => true);
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays, flags: Format);
        return mesh;

        byte[] ForEachCorner(Func<Part, byte[]> look) => [.. parts.SelectMany(part => Enumerable.Repeat(look(part), part.Shape.Corners.Length).SelectMany(bytes => bytes))];
    }

    /// <summary>What keeps the sun away. Wire and leaves let about half of it through: every other triangle of them stands in its way.</summary>
    internal static (Vector3[] Points, int[] Corners) Shade(IReadOnlyList<Part> parts) =>
        ([.. parts.SelectMany(part => part.Shape.Corners).Select(corner => corner.Point)], Faces(parts, face => face % 2 == 0));

    private static int[] Faces(IReadOnlyList<Part> parts, Func<int, bool> ofLeaves)
    {
        var faces = new List<int>(); var first = 0;
        foreach (var (shape, _, _) in parts)
        {
            var own = shape.Faces[0];
            for (var at = 0; at < own.Length; at += 3)
                if (shape.Cut == 0 || ofLeaves(at / 3)) faces.AddRange([first + own[at], first + own[at + 1], first + own[at + 2]]);
            first += shape.Corners.Length;
        }
        return [.. faces];
    }

    private static byte Share(float value) => (byte)MathF.Round(Math.Clamp(value, 0, 1) * byte.MaxValue);
}
