using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>How a surface that can be seen through mixes with what lies behind it.</summary>
internal enum FarVeil { None, Over, Added }

/// <summary>What a surface needs to look from far away as it does from near by.</summary>
/// <param name="Picture">Nothing for a surface that is one plain colour.</param>
/// <param name="Relief">The picture of its unevenness, or nothing.</param>
/// <param name="Glow">The picture of where it glows, or nothing if it does so evenly.</param>
/// <param name="Shine">The colour it shines back; alpha is how narrowly, as a share of <see cref="NarrowestShine"/>.</param>
/// <param name="Emits">The colour of its own light. For something bright it is the colour its picture is seen in.</param>
/// <param name="Strength">How many times that colour it gives off.</param>
/// <param name="Follows">Whoever places the thing may give it another colour of light, such as that of the region at this hour.</param>
/// <param name="Cut">What is less solid than this is a hole.</param>
/// <param name="Lying">It lies on another surface, like a poster, litter or the pits in a road.</param>
/// <param name="Bright">No light falls on it: it is always as bright as its picture.</param>
/// <param name="Falloff">How a veil thins out with the angle it is seen at: where that begins and ends, and how solid it is at both.</param>
internal sealed record NativeNifFarLook(string Picture, string? Relief, string? Glow, Color Shine, Color Emits, float Strength, bool Follows, float Cut, bool BothSides, bool Lying, bool Bright,
    FarVeil Veil, Vector4 Falloff)
{
    internal const float NarrowestShine = 255;
    // A surface that merely tints what lies behind it adds nothing from far off.
    private const float LeastSolid = .4f, LeastVeil = .02f;
    private static readonly Vector4 NoFalloff = new(1, 0, 1, 1);

    /// <summary>The look of a surface, or nothing if it cannot be seen from afar.</summary>
    internal static NativeNifFarLook? Of(FalloutNifFile source, FalloutNifObject[] properties)
    {
        var material = properties.OfType<FalloutNifMaterialProperty>().FirstOrDefault(); var alpha = properties.OfType<FalloutNifAlphaProperty>().FirstOrDefault();
        var both = properties.OfType<FalloutNifStencilProperty>().FirstOrDefault() is { } stencil && (stencil.Flags >> 10 & 3) == 3;
        return properties.OfType<FalloutNifNoLightingProperty>().FirstOrDefault() is { } bright ? OfBright(bright, material, alpha, both) :
            properties.OfType<FalloutNifShaderProperty>().FirstOrDefault() is { TextureSet: >= 0, RefractionStrength: 0 } lit &&
            source.ReadObject(lit.TextureSet) is FalloutNifShaderTextureSet { Textures: { Length: > 0 } pictures } && pictures[0].Length != 0 ? OfLit(lit, pictures, material, alpha, both) : null;
    }

    private static NativeNifFarLook? OfLit(FalloutNifShaderProperty shader, string[] pictures, FalloutNifMaterialProperty? material, FalloutNifAlphaProperty? alpha, bool both)
    {
        bool tested = alpha is not null && (alpha.Flags & 0x200) != 0, blended = alpha is not null && (alpha.Flags & 1) != 0, lying = NativeNifDecalDepth.Marks(shader.ShaderFlags);
        if (material is { Alpha: < LeastSolid } || lying && blended && !tested) return null;
        var shine = (shader.ShaderFlags & 1) == 0 || material is null ? new Color(0, 0, 0, 0) :
            new Color(material.Specular.R, material.Specular.G, material.Specular.B, material.Glossiness / NarrowestShine).Clamp();
        return new(FalloutNifSurfaceInputs.TexturePath(pictures[0]), PictureAt(1), PictureAt(2), shine, Emitted(material), material?.EmissiveMultiple ?? 0, TakesLight(shader.ShaderFlags), tested ? Cutting(alpha!) : blended ? .5f : 0, both, lying,
            Bright: false, FarVeil.None, NoFalloff);

        string? PictureAt(int slot) => pictures.Length > slot && pictures[slot].Length != 0 ? FalloutNifSurfaceInputs.TexturePath(pictures[slot]) : null;
    }

    private static NativeNifFarLook? OfBright(FalloutNifNoLightingProperty shader, FalloutNifMaterialProperty? material, FalloutNifAlphaProperty? alpha, bool both)
    {
        var state = FalloutNifAlphaState.ForNoLighting(shader, alpha);
        // What darkens the ground behind it, as painted shadows do, has no light to add.
        if (state.Blend == FalloutNifBlendMode.Multiply || state.Blend != FalloutNifBlendMode.Opaque && material is { Alpha: < LeastVeil }) return null;
        var veil = state.Blend switch
        {
            FalloutNifBlendMode.Opaque or FalloutNifBlendMode.Replace => FarVeil.None,
            FalloutNifBlendMode.Add or FalloutNifBlendMode.AddOne => FarVeil.Added,
            _ => FarVeil.Over
        };
        var falloff = (shader.ShaderFlags & 1u << 6) == 0 ? NoFalloff : FalloutNifAngleFalloff.Read(shader) is var angle
            ? new Vector4(Math.Abs(angle.StartCosine), Math.Abs(angle.StopCosine), angle.StartOpacity, angle.StopOpacity) : default;
        return new(shader.FileName.Length == 0 ? "" : FalloutNifSurfaceInputs.TexturePath(shader.FileName), null, null, new Color(0, 0, 0, 0),
            material is null ? Colors.White : Emitted(material) with { A = material.Alpha }, material?.EmissiveMultiple ?? 1, TakesLight(shader.ShaderFlags),
            state.TestEnabled ? Cutting(alpha!) : 0, both, NativeNifDecalDepth.Marks(shader.ShaderFlags), Bright: true, veil, falloff);
    }

    private static float Cutting(FalloutNifAlphaProperty alpha) => Math.Max(1, (int)alpha.Threshold) / 255f;

    private static bool TakesLight(uint flags) => (flags & NativeNifEmittanceMaterial.ShaderFlag) != 0;

    private static Color Emitted(FalloutNifMaterialProperty? material) => material is null ? Colors.Black :
        new Color(material.Emissive.R, material.Emissive.G, material.Emissive.B);
}
