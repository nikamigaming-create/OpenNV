using Godot;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static class NativeNifEffectMaterial
{
    internal const string ResourceIdentity = "Owned NIF no-lighting";
    private static readonly StringName ColorMultiplierParameter = "source_color_multiplier";
    private static readonly StringName EmissiveMultipleParameter = "source_emissive_multiple";
    private static readonly StringName EmissiveColorMetadata = "opennv_source_emissive_color";
    // The no-lighting material owner substitutes white only when the complete
    // resolved emissive colour is zero, preserving texture and vertex colour.
    internal const string ColorFallbackShader = """
        vec3 owned_no_light_color(vec3 color) {
            return all(equal(color, vec3(0.0))) ? vec3(1.0) : color;
        }
        """;

    private const string Fragment = $$"""
        shader_type spatial;
        render_mode unshaded, fog_disabled, __BLEND__, __DEPTH__, __CULL__;
        uniform sampler2D source_texture : filter_linear_mipmap, __REPEAT__;
        uniform bool source_has_texture;
        uniform vec4 source_color_multiplier;
        uniform float source_emissive_multiple;
        uniform vec2 source_uv_offset;
        uniform bool source_particle_atlas;
        uniform vec4 source_falloff;
        uniform bool falloff_enabled;
        uniform bool vertex_alpha_enabled;
        uniform bool source_store_encoded = false;
        uniform bool alpha_test_enabled;
        uniform int alpha_test_function;
        uniform float alpha_threshold;
        uniform vec2 source_fog_blend;
        {{NativeNifMaterialEnvironment.ShaderSource}}
        varying float source_view_opacity;
        varying float source_fog_factor;
        {{RetailVertexFog.ShaderSource}}
        {{FalloutNifFogBlend.ShaderSource}}
        {{FalloutNifAngleFalloff.ShaderSource}}
        {{NativeNifEmittanceMaterial.ShaderSource}}
        {{ColorFallbackShader}}
        {{NativeNifTextureTransform.ShaderSource}}
        {{NativeNifBillboard.ShaderSource}}
        __ADDRESSING__
        {{NativeNifDecalDepth.Declaration}}
        void vertex() {
            if (source_billboard_mode >= 0)
                MODELVIEW_MATRIX = VIEW_MATRIX * owned_billboard(MODEL_MATRIX, INV_VIEW_MATRIX);
            {{NativeNifDecalDepth.Vertex}}
            if (source_particle_atlas) UV = INSTANCE_CUSTOM.xz + UV * INSTANCE_CUSTOM.yw;
            UV = owned_texture_transform(UV);
            vec4 view_position = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
            source_fog_factor = owned_vertex_fog(view_position,
                PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units());
            source_view_opacity = 1.0;
            if (falloff_enabled) {
                vec3 view_normal = mat3(MODELVIEW_MATRIX) * NORMAL;
                source_view_opacity = owned_angle_opacity(dot(normalize(view_position.xyz), normalize(view_normal)), source_falloff);
            }
        }
        bool accepted(float alpha) {
            if (alpha_test_function == 0) return true;
            if (alpha_test_function == 1) return alpha < alpha_threshold;
            if (alpha_test_function == 2) return alpha == alpha_threshold;
            if (alpha_test_function == 3) return alpha <= alpha_threshold;
            if (alpha_test_function == 4) return alpha > alpha_threshold;
            if (alpha_test_function == 5) return alpha != alpha_threshold;
            if (alpha_test_function == 6) return alpha >= alpha_threshold;
            return false;
        }
        {{NativeNifMaterialEnvironment.TacticalVisibility}}
        void fragment() {
            if (owned_tactical_clip((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz, INV_VIEW_MATRIX[3].xyz)) discard;
            vec4 sampled = source_has_texture ? __SAMPLE__ : vec4(1.0);
            float alpha = sampled.a * source_color_multiplier.a;
            if (vertex_alpha_enabled) alpha *= COLOR.a;
            alpha *= source_view_opacity;
            if (alpha_test_enabled && !accepted(alpha)) discard;
            vec3 material_color = owned_emissive_color(source_color_multiplier.rgb, source_emissive_multiple);
            vec3 color = sampled.rgb * COLOR.rgb * owned_no_light_color(material_color);
            ALBEDO = owned_no_light_fog(color, owned_environment_fog_color(), source_fog_factor, source_fog_blend);
            // A rendered-menu target is composed as display-encoded UI. Undo
            // Godot's output transfer here, as for the device's lit surfaces.
            if (source_store_encoded)
                ALBEDO = mix(ALBEDO / 12.92, pow((max(ALBEDO, vec3(0.0)) + 0.055) / 1.055,
                    vec3(2.4)), step(vec3(0.04045), ALBEDO));
            __ALPHA_WRITE__
        }
        """;

    internal static ShaderMaterial Build(FalloutNifNoLightingProperty source,
        FalloutNifMaterialProperty? material, FalloutNifAlphaProperty? alpha, Texture2D? texture,
        bool doubleSided)
    {
        var state = FalloutNifAlphaState.ForNoLighting(source, alpha);
        var axes = FalloutNifTextureAddressing.WrapAxes(source.TextureClampMode);
        var mixedAddressing = axes.U != axes.V;
        var fog = FalloutNifFogBlend.Read(alpha?.Flags);
        var useFalloff = (source.ShaderFlags & (1u << 6)) != 0;
        var falloff = useFalloff ? FalloutNifAngleFalloff.Read(source) : new(1, 0, 1, 1);
        var blend = state.Blend switch
        {
            FalloutNifBlendMode.Add or FalloutNifBlendMode.AddOne => "blend_add",
            FalloutNifBlendMode.Premultiplied => "blend_premul_alpha",
            FalloutNifBlendMode.Multiply => "blend_mul",
            _ => "blend_mix",
        };
        var result = NativeHold.Keep(new ShaderMaterial
        {
            ResourceName = ResourceIdentity,
            Shader = NativeShaderPrograms.For(Fragment
                .Replace("__BLEND__", blend)
                .Replace("__DEPTH__", (source.ShaderFlags2 & 1) != 0 ? "depth_draw_always" : "depth_draw_never")
                .Replace("__CULL__", doubleSided ? "cull_disabled" : "cull_back")
                .Replace("__ALPHA_WRITE__", state.Blend == FalloutNifBlendMode.Opaque ? "" :
                    state.Blend is FalloutNifBlendMode.AddOne or FalloutNifBlendMode.Replace ? "ALPHA = 1.0;" : "ALPHA *= alpha;")
                .Replace("__REPEAT__", axes.U || axes.V ? "repeat_enable" : "repeat_disable")
                .Replace("__ADDRESSING__", mixedAddressing ? FalloutNifTextureAddressing.MixedTrilinearShaderSource : "")
                .Replace("__SAMPLE__", mixedAddressing ?
                    $"owned_mixed_trilinear(source_texture, UV, {source.TextureClampMode})" : "texture(source_texture, UV)")),
        });
        if (texture is not null) result.SetShaderParameter("source_texture", texture);
        result.SetShaderParameter("source_has_texture", texture is not null);
        result.SetShaderParameter(EmissiveMultipleParameter, material?.EmissiveMultiple ?? 1);
        result.SetMeta(EmissiveColorMetadata, material is null ? Vector3.One :
            new Vector3(material.Emissive.R, material.Emissive.G, material.Emissive.B));
        NativeNifEmittanceMaterial.Configure(result, source.ShaderFlags);
        NativeNifDecalDepth.Configure(result, source.ShaderFlags);
        result.SetShaderParameter(ColorMultiplierParameter, material is null ? Vector4.One :
            new Vector4(material.Emissive.R * material.EmissiveMultiple, material.Emissive.G * material.EmissiveMultiple,
                material.Emissive.B * material.EmissiveMultiple, material.Alpha));
        result.SetShaderParameter("source_falloff", new Vector4(falloff.StartCosine, falloff.StopCosine, falloff.StartOpacity, falloff.StopOpacity));
        result.SetShaderParameter("falloff_enabled", useFalloff);
        result.SetShaderParameter("vertex_alpha_enabled", (source.ShaderFlags & 8) != 0);
        result.SetShaderParameter("alpha_test_enabled", state.TestEnabled);
        result.SetShaderParameter("alpha_test_function", (int)state.TestFunction);
        result.SetShaderParameter("alpha_threshold", state.Threshold / 255.0f);
        result.SetShaderParameter("source_fog_blend", new Vector2(fog.Additive ? 1 : 0, fog.DestinationColor ? 1 : 0));
        result.SetMeta("opennv_nif_fog_owner", "projected-vertex;source-destination-blend-factor");
        result.SetMeta("opennv_nif_fog_unbound", "native-pass-admission-and-GPU-draw-association");
        result.SetMeta("opennv_nif_alpha_flags", alpha?.Flags ?? 0);
        result.SetMeta("opennv_nif_effective_blend", state.Blend.ToString());
        result.SetMeta("opennv_nif_alpha_owner", state.Blend == FalloutNifBlendMode.SourceAlpha &&
            (alpha is null || (alpha.Flags & 1) == 0) ? "no-lighting-falloff-pass" : "source-alpha-property");
        result.SetMeta("opennv_nif_angle_falloff", useFalloff);
        result.SetMeta("opennv_nif_texture_clamp_mode", source.TextureClampMode);
        result.SetMeta("opennv_nif_sampler_owner", mixedAddressing ?
            "independent-axis-bilinear-wrap;per-mip-clamp;source-derivative-trilinear" : "native-uniform-axis-trilinear");
        if (useFalloff) result.SetMeta("opennv_nif_falloff_owner", "vertex-view-normal-and-position;smooth-cosine-opacity");
        return result;
    }

    internal static Vector3 ReadEmissiveColor(ShaderMaterial material) =>
        material.GetMeta(EmissiveColorMetadata).AsVector3();

    internal static void ApplyEmissiveColor(ShaderMaterial material, Vector3 color)
    {
        material.SetMeta(EmissiveColorMetadata, color);
        var previous = material.GetShaderParameter(ColorMultiplierParameter).AsVector4();
        var multiple = material.GetShaderParameter(EmissiveMultipleParameter).AsSingle();
        material.SetShaderParameter(ColorMultiplierParameter, new Vector4(
            color.X * multiple, color.Y * multiple, color.Z * multiple, previous.W));
    }

    internal static void ApplyEmissiveMultiple(ShaderMaterial material, float multiple)
    {
        material.SetShaderParameter(EmissiveMultipleParameter, multiple);
        ApplyEmissiveColor(material, material.GetMeta(EmissiveColorMetadata).AsVector3());
    }
}
