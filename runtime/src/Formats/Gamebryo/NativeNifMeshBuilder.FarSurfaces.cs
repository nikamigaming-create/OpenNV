using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static partial class RuntimeNativeNifMeshBuilder
{
    /// <summary>One surface of a model at rest, as it needs to look from far away.</summary>
    /// <param name="Tangents">Four numbers for each corner: which way the picture runs there, and to which side it is turned. Nothing without relief.</param>
    internal sealed record FarSurface(Transform3D Place, Vector3[] Vertices, Vector3[] Normals, float[]? Tangents, Vector2[] Uv, Color[]? Colors, int[] Indices, NativeNifFarLook Look, FarTurning? Turning);

    /// <summary>Something that always turns to whoever looks at it. What belongs to it is placed as seen from its middle.</summary>
    internal sealed record FarTurning(Transform3D Middle, int Way);

    /// <summary>Every surface of a model that can be seen in its resting pose, without touching the scene.</summary>
    internal static List<FarSurface> FarSurfaces(FalloutNifFile source, float units)
    {
        var state = new BuildState(source, units, null);
        var found = new List<FarSurface>();
        Transform3D Place(FalloutNifTransform value) => new(GamebryoCoordinate.ConvertBasis(value.RotationRowMajor, value.Scale, "NIF local transform"),
            GamebryoCoordinate.ConvertVector(new(value.Translation.X, value.Translation.Y, value.Translation.Z)) * units);
        void Visit(int index, Transform3D place, int depth, FarTurning? turning = null)
        {
            if (index < 0 || depth > 64) return;
            var block = source.Blocks[index];
            if (block.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape")
            {
                Surface(source.ReadGeometry(index), place, depth, turning);
                return;
            }
            if (!block.TypeName.EndsWith("Node", StringComparison.Ordinal)) return;
            var node = source.ReadNode(index);
            if ((node.Flags & 1) != 0 || IsMarker(node.Name)) return;
            if (node.Range is { } range && (range.Current < range.Minimum || range.Current > range.Maximum)) return;
            var within = Within(place, node.Transform, depth);
            if (turning is null && node.Billboard is { } mode) (turning, within) = (new(within, NativeNifBillboard.WayOf(mode)), Transform3D.Identity);
            foreach (var child in node.Children) Visit(child, within, depth + 1, turning);
        }
        // Where a thing is placed takes the place of its model's own root.
        Transform3D Within(Transform3D place, FalloutNifTransform own, int depth) => depth == 0 ? place : place * Place(own);
        void Surface(FalloutNifGeometry geometry, Transform3D place, int depth, FarTurning? turning)
        {
            if ((geometry.Flags & 1) != 0 || geometry.SkinInstance != -1 || geometry.Data < 0 || IsMarker(geometry.Name)) return;
            if (NativeNifFarLook.Of(source, [.. geometry.Properties.Where(index => index >= 0).Select(source.ReadObject)]) is not { } look || turning is not null && !look.Veils) return;
            var data = source.ReadMeshData(geometry.Data);
            if (data.Vertices.Length == 0 || data.Triangles.Length == 0 || data.Normals.Length == 0 && !look.Bright) return;
            var arrays = state.PreparedArrays(geometry, data, cache: false);
            var count = arrays.Vertices.Length;
            if (arrays.Uv.Length != count && look.Picture.Length != 0) return;
            if (arrays.Tangents.Length == 0) look = look with { Relief = null };
            found.Add(new(Within(place, geometry.Transform, depth), arrays.Vertices, arrays.Normals.Length == count ? arrays.Normals : [.. Enumerable.Repeat(Vector3.Up, count)],
                look.Relief is null ? null : arrays.Tangents, arrays.Uv.Length == count ? arrays.Uv : new Vector2[count], Paint(geometry, data, arrays.Colors), arrays.Indices, look, turning));
        }
        Color[]? Paint(FalloutNifGeometry geometry, FalloutNifMeshData data, Color[] colors)
        {
            if (colors.Length != data.Vertices.Length) return null;
            foreach (var index in geometry.Properties.Where(index => index >= 0))
                switch (source.ReadObject(index))
                {
                    case FalloutNifNoLightingProperty bright: return (bright.ShaderFlags & 8) != 0 ? colors : Array.ConvertAll(colors, color => color with { A = 1 });
                    case FalloutNifShaderProperty lit:
                        bool tints = FalloutNifVertexColorState.Resolve(lit.ShaderFlags2, data.Vertices.Length, data.Colors.Length).Enabled, thins = (lit.ShaderFlags & 8) != 0;
                        return tints || thins ? Array.ConvertAll(colors, color => (tints ? color : Colors.White) with { A = thins ? color.A : 1 }) : null;
                }
            return null;
        }
        foreach (var root in source.Roots) Visit(root, Transform3D.Identity, 0);
        return found;
    }

    // Rocks and cliffs are shells without a bottom or a back. Wherever one of them can be seen from behind it is stone and not a hole.
    internal static bool Stone(IReadOnlyList<string> textures) => textures.Count > 0 && System.Text.RegularExpressions.Regex.IsMatch(textures[0], @"rock|cliff|canyon|boulder|stalag",
        System.Text.RegularExpressions.RegexOptions.IgnoreCase | System.Text.RegularExpressions.RegexOptions.CultureInvariant);

    // Only the game's own makers were meant to see these.
    private static bool IsMarker(string name) => name.Contains("EditorMarker", StringComparison.OrdinalIgnoreCase);
}
