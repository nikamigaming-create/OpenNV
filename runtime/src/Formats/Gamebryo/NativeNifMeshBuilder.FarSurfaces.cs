using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static partial class RuntimeNativeNifMeshBuilder
{
    /// <summary>One solid surface of a model at rest, as it needs to look from far away.</summary>
    /// <param name="Tangents">Four numbers for each corner: which way the picture runs there, and to which side it is turned. Nothing without relief.</param>
    /// <param name="Relief">The picture of its unevenness, or nothing.</param>
    /// <param name="Shine">The colour it shines back; alpha is how narrowly, as a share of <see cref="NarrowestShine"/>.</param>
    internal sealed record FarSurface(Transform3D Place, Vector3[] Vertices, Vector3[] Normals, float[]? Tangents, Vector2[] Uv, Color[]? Colors, int[] Indices,
        string Picture, string? Relief, Color Shine, float Cut, bool BothSides);

    internal const float NarrowestShine = 255;

    /// <summary>Every solid, painted surface of a model in its resting pose, without touching the scene.</summary>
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
            if ((node.Flags & 1) != 0 || node.Name.Contains("EditorMarker", StringComparison.OrdinalIgnoreCase)) return;
            if (node.Range is { } range && (range.Current < range.Minimum || range.Current > range.Maximum)) return;
            foreach (var child in node.Children) Visit(child, place * Place(node.Transform), depth + 1);
        }
        void Surface(FalloutNifGeometry geometry, Transform3D place)
        {
            if ((geometry.Flags & 1) != 0 || geometry.SkinInstance != -1 || geometry.Data < 0) return;
            var properties = geometry.Properties.Where(index => index >= 0).Select(source.ReadObject).ToArray();
            if (properties.OfType<FalloutNifShaderProperty>().FirstOrDefault() is not { TextureSet: >= 0 } shader ||
                (shader.ShaderFlags & FalloutNifSurfaceInputs.SinglePassDecalFlags) != 0 || shader.RefractionStrength != 0 ||
                source.ReadObject(shader.TextureSet) is not FalloutNifShaderTextureSet { Textures: { Length: > 0 } pictures } || pictures[0].Length == 0) return;
            var material = properties.OfType<FalloutNifMaterialProperty>().FirstOrDefault();
            if (material is { Alpha: < .4f }) return;
            // Glass and stains that only tint what lies behind them add nothing from far off.
            var alpha = properties.OfType<FalloutNifAlphaProperty>().FirstOrDefault(); var cut = 0f;
            if (alpha is not null && (alpha.Flags & 0x200) != 0) cut = Math.Max(1, (int)alpha.Threshold) / 255f; else if (alpha is not null && (alpha.Flags & 1) != 0) cut = .5f;
            var data = source.ReadMeshData(geometry.Data); if (data.Vertices.Length == 0 || data.Triangles.Length == 0 || data.Normals.Length == 0) return;
            var arrays = state.PreparedArrays(geometry, data, cache: false); if (arrays.Uv.Length != arrays.Vertices.Length) return;
            var painted = FalloutNifVertexColorState.Resolve(shader.ShaderFlags2, data.Vertices.Length, data.Colors.Length).Enabled && arrays.Colors.Length == arrays.Vertices.Length;
            var both = properties.OfType<FalloutNifStencilProperty>().FirstOrDefault() is { } stencil && (stencil.Flags >> 10 & 3) == 3;
            var relief = arrays.Tangents.Length != 0 && pictures.Length > 1 && pictures[1].Length != 0 ? FalloutNifSurfaceInputs.TexturePath(pictures[1]) : null;
            var shine = (shader.ShaderFlags & 1) == 0 || material is null ? Colors.Transparent with { R = 0, G = 0, B = 0 } :
                new Color(material.Specular.R, material.Specular.G, material.Specular.B, material.Glossiness / NarrowestShine).Clamp();
            found.Add(new(place * Place(geometry.Transform), arrays.Vertices, arrays.Normals, relief is null ? null : arrays.Tangents, arrays.Uv,
                painted ? arrays.Colors : null, arrays.Indices, FalloutNifSurfaceInputs.TexturePath(pictures[0]), relief, shine, cut, both));
        }
        foreach (var root in source.Roots) Visit(root, Transform3D.Identity, 0);
        return found;
    }
}
