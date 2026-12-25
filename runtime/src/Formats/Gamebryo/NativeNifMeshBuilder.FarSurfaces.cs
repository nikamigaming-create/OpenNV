using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static partial class RuntimeNativeNifMeshBuilder
{
    /// <summary>One surface of a model at rest, as it needs to look from far away.</summary>
    /// <param name="Tangents">Four numbers for each corner: which way the picture runs there, and to which side it is turned. Nothing without relief.</param>
    internal sealed record FarSurface(Transform3D Place, Vector3[] Vertices, Vector3[] Normals, float[]? Tangents, Vector2[] Uv, Color[]? Colors, int[] Indices, NativeNifFarLook Look);

    /// <summary>Every surface of a model that can be seen in its resting pose, without touching the scene.</summary>
    internal static List<FarSurface> FarSurfaces(FalloutNifFile source, float units)
    {
        var state = new BuildState(source, units, null); var found = new List<FarSurface>();
        Transform3D Place(FalloutNifTransform value) => new(GamebryoCoordinate.ConvertBasis(value.RotationRowMajor, value.Scale, "NIF local transform"),
            GamebryoCoordinate.ConvertVector(new(value.Translation.X, value.Translation.Y, value.Translation.Z)) * units);
        void Visit(int index, Transform3D place, int depth)
        {
            if (index < 0 || depth > 64) return;
            var block = source.Blocks[index];
            if (block.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape") { Surface(source.ReadGeometry(index), place); return; }
            if (block.TypeName == "NiBillboardNode" || !block.TypeName.EndsWith("Node", StringComparison.Ordinal)) return;
            var node = source.ReadNode(index);
            if ((node.Flags & 1) != 0 || IsMarker(node.Name)) return;
            if (node.Range is { } range && (range.Current < range.Minimum || range.Current > range.Maximum)) return;
            foreach (var child in node.Children) Visit(child, place * Place(node.Transform), depth + 1);
        }
        void Surface(FalloutNifGeometry geometry, Transform3D place)
        {
            if ((geometry.Flags & 1) != 0 || geometry.SkinInstance != -1 || geometry.Data < 0 || IsMarker(geometry.Name)) return;
            if (NativeNifFarLook.Of(source, [.. geometry.Properties.Where(index => index >= 0).Select(source.ReadObject)]) is not { } look) return;
            var data = source.ReadMeshData(geometry.Data); if (data.Vertices.Length == 0 || data.Triangles.Length == 0 || data.Normals.Length == 0 && !look.Bright) return;
            var arrays = state.PreparedArrays(geometry, data, cache: false); var count = arrays.Vertices.Length;
            if (arrays.Uv.Length != count && look.Picture.Length != 0) return;
            if (arrays.Tangents.Length == 0) look = look with { Relief = null };
            found.Add(new(place * Place(geometry.Transform), arrays.Vertices, arrays.Normals.Length == count ? arrays.Normals : [.. Enumerable.Repeat(Vector3.Up, count)],
                look.Relief is null ? null : arrays.Tangents, arrays.Uv.Length == count ? arrays.Uv : new Vector2[count], Paint(geometry, data, arrays.Colors), arrays.Indices, look));
        }
        // Only a veil thins out where its paint does.
        Color[]? Paint(FalloutNifGeometry geometry, FalloutNifMeshData data, Color[] colors)
        {
            if (colors.Length != data.Vertices.Length) return null;
            foreach (var index in geometry.Properties.Where(index => index >= 0))
                switch (source.ReadObject(index))
                {
                    case FalloutNifNoLightingProperty bright: return (bright.ShaderFlags & 8) != 0 ? colors : Array.ConvertAll(colors, color => color with { A = 1 });
                    case FalloutNifShaderProperty lit when FalloutNifVertexColorState.Resolve(lit.ShaderFlags2, data.Vertices.Length, data.Colors.Length).Enabled:
                        return Array.ConvertAll(colors, color => color with { A = 1 });
                }
            return null;
        }
        foreach (var root in source.Roots) Visit(root, Transform3D.Identity, 0);
        return found;
    }

    // Only the game's own makers were meant to see these.
    private static bool IsMarker(string name) => name.Contains("EditorMarker", StringComparison.OrdinalIgnoreCase);
}
