using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>
/// What a surface is painted with. Light falls on the first three: a solid one, one that is mixed with what lies behind it yet hides it, like
/// leaves, and one that is only mixed, like glass or a poster. The others are veils: they cover, add light or darken by themselves.
/// </summary>
internal enum FarPaint { Solid, Leaves, Film, Over, Added, Darkened }

/// <summary>What a surface mirrors.</summary>
/// <param name="Mask">The picture of where it does so, or nothing if that is as its relief says.</param>
/// <param name="Lit">The mirrored light grows and fades with the light on the surface.</param>
internal sealed record FarMirror(string Surroundings, string? Mask, float Strength, bool Lit);

/// <summary>What a surface needs to look from far away as it does from near by.</summary>
/// <param name="Picture">Nothing for a surface that is one plain colour.</param>
/// <param name="Relief">The picture of its unevenness, or nothing.</param>
/// <param name="Glow">The picture of where it glows, or nothing if it does so evenly.</param>
/// <param name="Shine">The colour it shines back; alpha is how narrowly, as a share of <see cref="NarrowestShine"/>.</param>
/// <param name="Emits">The colour of its own light. For something bright it is the colour its picture is seen in. Alpha is how solid the whole surface is.</param>
/// <param name="Strength">How many times that colour it gives off.</param>
/// <param name="Follows">Whoever places the thing may give it another colour of light, such as that of the region at this hour.</param>
/// <param name="Cut">What is less solid than this is a hole.</param>
/// <param name="Lying">It lies on another surface, like a poster, litter or the pits in a road.</param>
/// <param name="Bright">No light falls on it: it is always as bright as its picture.</param>
/// <param name="Falloff">How a veil thins out with the angle it is seen at: where that begins and ends, and how solid it is at both.</param>
internal sealed record NativeNifFarLook(string Picture, string? Relief, string? Glow, Color Shine, Color Emits, float Strength, bool Follows, float Cut, bool BothSides, bool Lying, bool Bright,
    FarPaint Paint, Vector4 Falloff, FarMirror? Mirror = null)
{
    internal const float NarrowestShine = 255;
    private static readonly Vector4 NoFalloff = new(1, 0, 1, 1);

    private const uint MirrorsWithTheLight = 1u << 15;

    internal bool Veils => Paint >= FarPaint.Over;

    /// <summary>The look of a surface, or nothing if it cannot be seen at all.</summary>
    internal static NativeNifFarLook? Of(FalloutNifFile source, FalloutNifObject[] properties)
    {
        var material = properties.OfType<FalloutNifMaterialProperty>().FirstOrDefault();
        var alpha = properties.OfType<FalloutNifAlphaProperty>().FirstOrDefault();
        var both = properties.OfType<FalloutNifStencilProperty>().FirstOrDefault() is { } stencil && (stencil.Flags >> 10 & 3) == 3;
        return properties.OfType<FalloutNifNoLightingProperty>().FirstOrDefault() is { } bright ? OfBright(bright, material, alpha, both) :
            properties.OfType<FalloutNifShaderProperty>().FirstOrDefault() is { TextureSet: >= 0, RefractionStrength: 0 } lit &&
            source.ReadObject(lit.TextureSet) is FalloutNifShaderTextureSet { Textures: { Length: > 0 } pictures } && pictures[0].Length != 0 ? OfLit(lit, pictures, material, alpha, both) : null;
    }

    private static NativeNifFarLook? OfLit(FalloutNifShaderProperty shader, string[] pictures, FalloutNifMaterialProperty? material, FalloutNifAlphaProperty? alpha, bool both)
    {
        var state = FalloutNifAlphaState.ForLighting(shader, alpha);
        var paint = state.Blend == FalloutNifBlendMode.Opaque ? FarPaint.Solid : (shader.ShaderFlags2 & 1) != 0 ? FarPaint.Leaves : FarPaint.Film;
        var shine = (shader.ShaderFlags & 1) == 0 || material is null ? new Color(0, 0, 0, 0) :
            new Color(material.Specular.R, material.Specular.G, material.Specular.B, material.Glossiness / NarrowestShine).Clamp();
        return new(FalloutNifSurfaceInputs.TexturePath(pictures[0]), PictureAt(1), PictureAt(2), shine, Emitted(material) with { A = material?.Alpha ?? 1 }, material?.EmissiveMultiple ?? 0, TakesLight(shader.ShaderFlags), state.TestEnabled ? Cutting(alpha!) : 0,
            both || alpha is null && RuntimeNativeNifMeshBuilder.Stone(pictures), NativeNifDecalDepth.Marks(shader.ShaderFlags), Bright: false, paint, NoFalloff, Mirrored());

        FarMirror? Mirrored() => PictureAt(4) is { } surroundings
            ? new(surroundings, PictureAt(5), (shader.ShaderFlags & 1u << 17) != 0 ? 1 : shader.EnvironmentMapScale, (shader.ShaderFlags2 & MirrorsWithTheLight) != 0) : null;
        string? PictureAt(int slot) => pictures.Length > slot && pictures[slot].Length != 0 ? FalloutNifSurfaceInputs.TexturePath(pictures[slot]) : null;
    }

    private static NativeNifFarLook? OfBright(FalloutNifNoLightingProperty shader, FalloutNifMaterialProperty? material, FalloutNifAlphaProperty? alpha, bool both)
    {
        var state = FalloutNifAlphaState.ForNoLighting(shader, alpha);
        var paint = state.Blend switch
        {
            FalloutNifBlendMode.Opaque or FalloutNifBlendMode.Replace => FarPaint.Solid,
            FalloutNifBlendMode.Add or FalloutNifBlendMode.AddOne => FarPaint.Added,
            FalloutNifBlendMode.Multiply => FarPaint.Darkened,
            _ => FarPaint.Over
        };
        var falloff = (shader.ShaderFlags & 1u << 6) == 0 ? NoFalloff : FalloutNifAngleFalloff.Read(shader) is var angle
            ? new Vector4(Math.Abs(angle.StartCosine), Math.Abs(angle.StopCosine), angle.StartOpacity, angle.StopOpacity) : default;
        return new(shader.FileName.Length == 0 ? "" : FalloutNifSurfaceInputs.TexturePath(shader.FileName), null, null, new Color(0, 0, 0, 0),
            material is null ? Colors.White : Emitted(material) with { A = material.Alpha }, material?.EmissiveMultiple ?? 1, TakesLight(shader.ShaderFlags),
            state.TestEnabled ? Cutting(alpha!) : 0, both, NativeNifDecalDepth.Marks(shader.ShaderFlags), Bright: true, paint, falloff);
    }

    private static float Cutting(FalloutNifAlphaProperty alpha) => Math.Max(1, (int)alpha.Threshold) / 255f;

    private static bool TakesLight(uint flags) => (flags & NativeNifEmittanceMaterial.ShaderFlag) != 0;

    private static Color Emitted(FalloutNifMaterialProperty? material) => material is null ? Colors.Black :
        new Color(material.Emissive.R, material.Emissive.G, material.Emissive.B);
}
