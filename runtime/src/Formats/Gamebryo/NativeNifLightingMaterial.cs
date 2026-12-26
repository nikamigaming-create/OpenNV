using System.Text;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Formats.Gamebryo;

// SLS samples diffuse bytes in the encoded domain. StandardMaterial3D applies
// an sRGB decode and a PBR BRDF, so it cannot feed the source HDR/cinematic pass.
internal static class NativeNifLightingMaterial
{
    internal const string ResourceIdentity = "Owned NIF SLS lighting";
    private readonly record struct ShaderKey(string Modes, bool Repeat, FalloutNifBlendMode Blend,
        bool TestEnabled, byte TestFunction, byte Threshold);
    private static readonly Dictionary<ShaderKey, Shader> Shaders = [];
    internal static Action<bool, double>? BuildObserver { get; set; }

    internal static ShaderMaterial Build(StandardMaterial3D textures, FalloutNifShaderProperty source,
        FalloutNifMaterialProperty? material, FalloutNifAlphaProperty? alpha, FalloutNifVertexColorState vertexColors,
        Texture2D? height = null)
    {
        var observer = BuildObserver;
        var started = observer is null ? 0 : System.Diagnostics.Stopwatch.GetTimestamp();
        var compiled = GetShader(source, alpha, textures.CullMode, textures.TextureRepeat, out var created);
        var result = NativeHold.Keep(new ShaderMaterial { Shader = compiled, ResourceName = ResourceIdentity });
        if (textures.NextPass is ShaderMaterial environment && environment.HasMeta("opennv_environment_light_fade"))
        {
            // Compose the source cube contribution with source lighting before
            // output transfer. A separate Godot additive pass added encoded
            // cube samples to an already decoded target and brightened shadows.
            result.SetShaderParameter("use_environment", true);
            result.SetShaderParameter("environment_light_fade", environment.GetMeta("opennv_environment_light_fade"));
            foreach (var name in new[] { "environment_cube", "environment_2d", "use_environment_2d", "environment_mask", "use_environment_mask", "environment_scale" })
                result.SetShaderParameter(name, environment.GetShaderParameter(name));
            result.SetMeta("opennv_environment_texture_kind", environment.GetMeta("opennv_environment_texture_kind"));
        }
        else if (textures.NextPass is not null)
            throw new NotSupportedException("Source SLS next pass has no composition owner.");
        SetTexture(result, "base", textures.AlbedoTexture);
        SetTexture(result, "normal", textures.NormalTexture);
        SetTexture(result, "emissive", textures.EmissionTexture);
        result.SetShaderParameter("use_parallax", height is not null);
        if (height is not null) result.SetShaderParameter("height_map", height);
        var color = textures.AlbedoColor;
        var hair = (source.ShaderFlags & FalloutNpcAppearanceHairColor.ShaderFlag) != 0;
        result.SetShaderParameter("use_hair", hair);
        result.SetShaderParameter("hair_tint", new Vector3(color.R, color.G, color.B));
        result.SetShaderParameter("base_factor", hair ? new Vector4(1, 1, 1, color.A) : new Vector4(color.R, color.G, color.B, color.A));
        result.SetShaderParameter("use_vertex_color", vertexColors.Enabled);
        result.SetShaderParameter("use_vertex_alpha", (source.ShaderFlags & 8) != 0);
        result.SetShaderParameter("emissive_color", material is null ? Vector3.Zero :
            new Vector3(material.Emissive.R, material.Emissive.G, material.Emissive.B));
        result.SetShaderParameter("emissive_multiple", material?.EmissiveMultiple ?? 0);
        result.SetShaderParameter("source_specular", (source.ShaderFlags & 1) == 0 || material is null ? Vector3.Zero :
            new Vector3(material.Specular.R, material.Specular.G, material.Specular.B));
        result.SetShaderParameter("source_glossiness", material?.Glossiness ?? 1);
        result.SetMeta("opennv_nif_shader_flags", source.ShaderFlags);
        result.SetMeta("opennv_nif_shader_flags2", source.ShaderFlags2);
        result.SetMeta("opennv_nif_effective_shader_flags2", vertexColors.EffectiveFlags2);
        // This source selector belongs to local-map rendering. The ordinary
        // world pass retains its geometry and lighting independently.
        result.SetMeta("opennv_nif_local_map_hide_secret", (source.ShaderFlags & FalloutNifSurfaceInputs.LocalMapHideSecretFlag) != 0);
        result.SetMeta("opennv_nif_vertex_color_owner", "bound-geometry-colour-buffer");
        result.SetMeta("opennv_nif_alpha_flags", alpha?.Flags ?? 0);
        result.SetMeta("opennv_source_lighting_domain", "encoded");
        NativeNifDecalDepth.Configure(result, source.ShaderFlags);
        if (height is not null) result.SetMeta("opennv_parallax_owner", "source-height-red-vertex-tangent-eye-offset;coverage-glow-original-uv");
        NativeNifEmittanceMaterial.Configure(result, source.ShaderFlags);
        if (hair)
        {
            result.SetMeta("opennv_hair_rgb", new Vector3(color.R, color.G, color.B));
            result.SetMeta("opennv_hair_layer_slot", 2);
            result.SetMeta("opennv_hair_vertex_semantics", "green-tint-mask;not-diffuse-rgb");
            result.SetMeta("opennv_hair_unbound", "native-variant-selection,anisotropic-specular,partial-precision");
        }
        result.SetMeta("opennv_source_lighting_parity", "unverified-light-selection-shadows-specular");
        observer?.Invoke(created, System.Diagnostics.Stopwatch.GetElapsedTime(started).TotalMilliseconds);
        return result;
    }

    private static Shader GetShader(FalloutNifShaderProperty source, FalloutNifAlphaProperty? alpha,
        BaseMaterial3D.CullModeEnum cullMode, bool textureRepeat, out bool created)
    {
        var state = FalloutNifAlphaState.ForLighting(source, alpha);
        var modes = new List<string> { "ambient_light_disabled", "specular_disabled",
            cullMode == BaseMaterial3D.CullModeEnum.Disabled ? "cull_disabled" :
                cullMode == BaseMaterial3D.CullModeEnum.Front ? "cull_front" : "cull_back",
            (source.ShaderFlags2 & 1) != 0 ? "depth_draw_always" : "depth_draw_never" };
        if ((source.ShaderFlags & (1u << 31)) == 0) modes.Add("depth_test_disabled");
        modes.Add(state.Blend switch
        {
            FalloutNifBlendMode.Add or FalloutNifBlendMode.AddOne => "blend_add",
            FalloutNifBlendMode.Multiply => "blend_mul",
            FalloutNifBlendMode.Premultiplied => "blend_premul_alpha",
            _ => "blend_mix",
        });
        var repeat = textureRepeat ? "repeat_enable" : "repeat_disable";
        var modeText = string.Join(", ", modes);
        var key = new ShaderKey(modeText, textureRepeat, state.Blend, state.TestEnabled,
            state.TestEnabled ? state.TestFunction : (byte)0, state.TestEnabled ? state.Threshold : (byte)0);
        // Models are made on more than one thread.
        Shader? compiled;
        lock (Shaders) created = !Shaders.TryGetValue(key, out compiled);
        if (created)
        {
            var code = new StringBuilder($$"""
                shader_type spatial;
                render_mode {{modeText}};
                uniform sampler2D base_map : filter_linear_mipmap_anisotropic, {{repeat}};
                uniform sampler2D normal_map : filter_linear_mipmap_anisotropic, {{repeat}};
                uniform sampler2D emissive_map : filter_linear_mipmap_anisotropic, {{repeat}};
                uniform sampler2D height_map : filter_linear_mipmap_anisotropic, {{repeat}};
                uniform bool use_parallax;
                uniform bool use_base_map;
                uniform bool use_normal_map;
                uniform bool use_emissive_map;
                uniform bool use_vertex_alpha;
                uniform bool use_vertex_color;
                uniform bool use_hair;
                uniform vec3 hair_tint;
                uniform vec4 base_factor;
                uniform vec3 emissive_color;
                uniform float emissive_multiple;
                uniform vec3 source_specular;
                uniform float source_glossiness;
                uniform samplerCube environment_cube;
                uniform sampler2D environment_2d;
                uniform bool use_environment_2d;
                uniform sampler2D environment_mask : filter_linear_mipmap_anisotropic, {{repeat}};
                uniform bool use_environment;
                uniform bool use_environment_mask;
                uniform bool environment_light_fade;
                uniform float environment_scale;
                {{NativeNifDecalDepth.Declaration}}
                {{NativeNifMaterialEnvironment.ShaderSource}}
                varying float source_fog_factor;
                varying float source_specular_mask;
                varying vec3 source_tangent_eye;
                {{FalloutNifSurfaceInputs.ParallaxShaderSource}}
                {{NativeNifPointLighting.ShaderSource}}
                {{FalloutNifHairShading.ShaderSource}}
                {{RetailVertexFog.ShaderSource}}
                {{NativeNifEmittanceMaterial.ShaderSource}}
                {{NativeExteriorDetailBlend.NearDeclarations}}
                {{NativeNifBillboard.ShaderSource}}
                {{NativeLeafGaps.ShaderSource}}
                {{RetailLighting.ShineSource}}
                void vertex() {
                    if (source_billboard_mode >= 0) {
                        MODELVIEW_MATRIX = VIEW_MATRIX * owned_billboard(MODEL_MATRIX, INV_VIEW_MATRIX);
                        MODELVIEW_NORMAL_MATRIX = mat3(MODELVIEW_MATRIX);
                    }
                    {{NativeNifDecalDepth.Vertex}}
                    {{NativeExteriorDetailBlend.NearVertex}}
                    if (use_parallax) {
                        vec3 local_eye = normalize(inverse(MODELVIEW_MATRIX)[3].xyz - VERTEX);
                        source_tangent_eye = normalize(vec3(dot(TANGENT, local_eye), dot(BINORMAL, local_eye), dot(NORMAL, local_eye)));
                    }
                    source_fog_factor = owned_vertex_fog(MODELVIEW_MATRIX * vec4(VERTEX, 1.0),
                        PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units());
                }
                {{NativeNifMaterialEnvironment.TacticalVisibility}}
                void fragment() {
                    if (owned_tactical_clip((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz, INV_VIEW_MATRIX[3].xyz)) discard;
                    {{NativeExteriorDetailBlend.NearFragment}}
                    vec4 base = use_base_map ? texture(base_map, UV) : vec4(1.0);
                    vec2 material_uv = UV;
                    if (use_parallax) {
                        material_uv = owned_parallax_uv(UV, texture(height_map, UV).r, source_tangent_eye);
                        base.rgb = texture(base_map, material_uv).rgb;
                    }
                    if (use_hair) {
                        vec4 layer = use_emissive_map ? texture(emissive_map, UV) : vec4(0.0);
                        base.rgb = owned_hair_base(base.rgb, layer, hair_tint, use_vertex_color ? COLOR.g : 1.0);
                    } else if (use_vertex_color) {
                        base.rgb *= COLOR.rgb;
                    }
                    base *= base_factor;
                    if (use_vertex_alpha) base.a *= COLOR.a;
                    {{(state.TestEnabled ? $"if (!({TestExpression(state.TestFunction, state.Threshold, state.Blend)})) discard;" : "")}}
                    source_specular_mask = 1.0; vec3 mapped_normal = vec3(0.0, 0.0, 1.0);
                    if (use_normal_map) {
                        vec4 normal_sample = texture(normal_map, material_uv);
                        mapped_normal = normal_sample.rgb * 2.0 - 1.0; vec3 tangent_normal = normalize(mapped_normal);
                        NORMAL = normalize(TANGENT * tangent_normal.x + BINORMAL * tangent_normal.y + NORMAL * tangent_normal.z);
                        source_specular_mask = normal_sample.a;
                    }
                    owned_unevenness = owned_uneven(NORMAL, mapped_normal);
                    vec3 reflection = vec3(0.0);
                    if (use_environment) {
                        vec3 reflected_view = reflect(-normalize(VIEW), NORMAL);
                        vec3 reflected_world = normalize((INV_VIEW_MATRIX * vec4(reflected_view, 0.0)).xyz);
                        float mask = use_environment_mask ? texture(environment_mask, UV).r : source_specular_mask;
                        vec3 sample_color = use_environment_2d ? texture(environment_2d, reflected_world.xy).rgb
                            : texture(environment_cube, reflected_world).rgb;
                        reflection = sample_color * mask * environment_scale;
                    }
                    vec3 lit = base.rgb + (environment_light_fade ? reflection : vec3(0.0));
                    ALBEDO = lit;
                    vec3 glow = use_emissive_map ? texture(emissive_map, UV).rgb : vec3(1.0);
                    EMISSION = lit * (owned_environment_ambient() * owned_sky_open(FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz) + owned_point_irradiance(VERTEX, NORMAL, VIEW, false));
                    // Source SLS applies diffuse/vertex colour to the complete
                    // ambient + emittance + lighting sum, including glow.
                    if (!use_hair) EMISSION += base.rgb * glow * owned_emissive_color(emissive_color * emissive_multiple, emissive_multiple);
                    if (!environment_light_fade) EMISSION += reflection;
                    EMISSION = owned_output_color(EMISSION);
                    FOG = vec4(owned_environment_fog_color(), source_fog_factor);
                    {{(state.Blend == FalloutNifBlendMode.Opaque ? "" : state.Blend is FalloutNifBlendMode.AddOne or FalloutNifBlendMode.Replace ? "ALPHA = 1.0;" : "ALPHA *= base.a;")}}
                }
                """);
            RetailLighting.AppendDiffuseLightFunction(code, isolatedInputs: true);
            // Specular remains a separate source lane. This is the NIF gloss core;
            // native variant/constant and per-light selection still require matching.
            RetailLighting.AddShine(code, "source_specular * source_specular_mask", "source_glossiness");
            var pass = new NativeSurfacePass(modeText, textureRepeat,
                state.TestEnabled ? $"if (!({TestExpression(state.TestFunction, state.Threshold)})) discard;" : "", state.Blend);
            compiled = pass.Describe(NativeShare.Share(new Shader { Code = code.ToString() }));
            lock (Shaders) if (!Shaders.TryAdd(key, compiled)) compiled = Shaders[key];
        }
        return compiled!;
    }

    internal static void SetTexture(ShaderMaterial material, string slot, Texture2D? texture)
    {
        if (texture is not null) material.SetShaderParameter(slot + "_map", texture);
        material.SetShaderParameter("use_" + slot + "_map", texture is not null);
    }

    // What has gaps keeps as much of itself as there is, however far away it is.
    private static string TestExpression(byte function, byte threshold, FalloutNifBlendMode blend) => function is not (4 or 6)
        ? TestExpression(function, threshold)
        : TestExpression(function, threshold).Replace(Number(threshold), $"(use_base_map ? leaf_least({Number(threshold)}, textureQueryLod(base_map, UV).x, textureSize(base_map, 0), " +
            $"(INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz, {(blend == FalloutNifBlendMode.Opaque ? "false" : "true")}) : {Number(threshold)})", StringComparison.Ordinal);

    private static string Number(byte threshold)
    {
        var value = (threshold / 255.0f).ToString("R", System.Globalization.CultureInfo.InvariantCulture);
        return value.Contains('.') || value.Contains('E') ? value : value + ".0";
    }

    private static string TestExpression(byte function, byte threshold)
    {
        var value = Number(threshold);
        return function switch
        {
            0 => "true",
            1 => $"base.a < {value}",
            2 => $"base.a == {value}",
            3 => $"base.a <= {value}",
            4 => $"base.a > {value}",
            5 => $"base.a != {value}",
            6 => $"base.a >= {value}",
            7 => "false",
            _ => throw new InvalidDataException("Invalid NIF alpha test function."),
        };
    }
}
