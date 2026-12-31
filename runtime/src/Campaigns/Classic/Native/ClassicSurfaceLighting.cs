using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The classic room has one Godot lighting environment. Interpret the owned
/// diffuse, normal, gloss, glow and environment mask as material inputs for
/// it. A gloss map is not a measured roughness or metalness map. Keep the
/// conversion here, outside the modern titles' source lighting path.
/// </summary>
internal static class ClassicSurfaceLighting
{
    private static readonly Dictionary<(NativeSurfacePass Pass, bool Plant), Shader> Programs = [];

    internal static bool Bind(ShaderMaterial material, bool plant)
    {
        if (material.HasMeta("classic_physical_surface")) return true;
        var pass = NativeSurfacePass.For(material.Shader);
        if (pass is null) return false;
        if (material.HasMeta("classic_doubled")) pass = pass with { RasterModes = pass.RasterModes.Replace("cull_disabled", "cull_back") };
        else if (material.HasMeta("classic_open_shell")) pass = pass with { RasterModes = pass.RasterModes.Replace("cull_back", "cull_disabled") };
        if (material.HasMeta("classic_opaque_coverage")) pass = pass with { Blend = FalloutNifBlendMode.Opaque };
        Shader? program;
        lock (Programs) if (!Programs.TryGetValue((pass, plant), out program))
        {
            program = NativeHold.Keep(new Shader { Code = Generate(pass, plant) });
            Programs.Add((pass, plant), program);
        }
        // Preserve the material itself. Animated properties and texture
        // swaps remain bound to these exact uniforms by the NIF graph.
        material.Shader = program;
        material.SetMeta("classic_physical_surface", pass.Face ? "skin" : plant ? "foliage" : "surface");
        return true;
    }

    /// <summary>The same skin, but shining in a colour of its own. Anything else is left as it is.</summary>
    internal static Material Glowing(Material material, Color colour)
    {
        var light = colour.SrgbToLinear();
        return SkinWith(material, "skin_glow", new Vector3(light.R, light.G, light.B));
    }

    /// <summary>The same skin with a picture painted on it, which covers it where the picture is opaque.</summary>
    internal static Material Painted(Material material, Texture2D paint) => SkinWith(material, "skin_paint", paint);

    private static Material SkinWith(Material material, string trait, Variant value)
    {
        if (material is not ShaderMaterial skin || NativeSurfacePass.For(skin.Shader) is not { Face: true }) return material;
        var changed = (ShaderMaterial)skin.Duplicate();
        changed.ResourceName = skin.ResourceName;
        changed.SetShaderParameter(trait, value);
        return NativeHold.Keep(changed);
    }

    private static string Generate(NativeSurfacePass pass, bool plant)
    {
        var modes = pass.RasterModes.Split(", ").Where(mode => mode is not ("ambient_light_disabled" or "specular_disabled"));
        var raster = string.Join(", ", modes);
        var tile = pass.Repeat ? "repeat_enable" : "repeat_disable";
        var alpha = pass.Blend switch
        {
            FalloutNifBlendMode.Opaque => "",
            FalloutNifBlendMode.AddOne or FalloutNifBlendMode.Replace => "ALPHA = 1.;",
            _ => "ALPHA = base.a;"
        };
        var face = pass.Face;
        return $$"""
            shader_type spatial;
            render_mode diffuse_burley, specular_schlick_ggx, {{raster}};
            uniform sampler2D base_map : filter_linear_mipmap_anisotropic, {{tile}};
            uniform sampler2D normal_map : filter_linear_mipmap_anisotropic, {{tile}};
            uniform vec3 source_specular;
            uniform float source_glossiness;
            uniform vec3 own_dye = vec3(1.);
            {{(plant ? "uniform vec3 leaf_dye = vec3(1.);" : "")}}
            {{(face ? SkinInputs(tile) : SurfaceInputs(tile))}}

            vec3 linear_color(vec3 c) {
                c = max(c, vec3(0.));
                return mix(c / 12.92, pow((c + .055) / 1.055, vec3(2.4)), step(vec3(.04045), c));
            }

            void vertex() {
                {{(plant ? Wind : "")}}
                {{(face ? "" : Parallax)}}
            }

            void fragment() {
                {{(face ? Skin : Surface)}}
                {{pass.AlphaTest}}
                {{alpha}}
                float gloss_mask = clamp(detail.a, 0., 1.);
                vec3 n = normalize(detail.rgb * 2. - 1.);
                vec3 mapped = TANGENT * n.x + BINORMAL * n.y + NORMAL * n.z;
                if (dot(mapped, mapped) > .0001) NORMAL = normalize(mapped);
                {{(plant ? "if (!FRONT_FACING) NORMAL = -NORMAL;" : "")}}
                ALBEDO = linear_color(base.rgb);
                float spec = clamp(max(max(source_specular.r, source_specular.g),source_specular.b), 0., 1.);
                // Convert the Blinn exponent to perceptual GGX roughness,
                // retaining the local specular mask on worn surfaces.
                float coat = pow(2. / (max(0., source_glossiness) + 2.), .25);
                ROUGHNESS = clamp(mix(.89, coat, sqrt(gloss_mask * spec)), .26, .96);
                SPECULAR = mix(.21, .52, spec * gloss_mask);
                {{(face ? SkinFinish : Finish)}}
                {{(plant ? "ALBEDO *= leaf_dye;" + Leaf : "")}}
            }
            """;
    }

    private static string SkinInputs(string tile) => $$"""
        uniform sampler2D base_mod_map : filter_linear_mipmap_anisotropic, {{tile}};
        uniform sampler2D detail_mod_map : filter_linear_mipmap_anisotropic, {{tile}};
        uniform bool use_source_vertex_color;
        uniform vec3 source_ambient_rgb;
        uniform vec3 skin_glow = vec3(0.);
        uniform sampler2D skin_paint : source_color, hint_default_transparent, filter_linear_mipmap_anisotropic, repeat_disable;
        """;

    private const string Skin = """
        vec4 base = texture(base_map, UV);
        base.rgb = min(base.rgb * own_dye, vec3(1.));
        vec3 tone = texture(base_mod_map, UV).rgb;
        vec3 fine = texture(detail_mod_map, UV).rgb;
        base.rgb = (base.rgb + 2. * (tone - .5)) * 4. * fine;
        if (use_source_vertex_color) base.rgb *= COLOR.rgb;
        vec4 detail = texture(normal_map, UV);
        """;

    private const string SkinFinish = """
        vec4 paint = texture(skin_paint, UV);
        ALBEDO = mix(ALBEDO, paint.rgb, paint.a);
        ROUGHNESS = clamp(ROUGHNESS, .53, .82);
        SPECULAR *= .83;
        SSS_STRENGTH = .1;
        BACKLIGHT = ALBEDO * vec3(.2, .065, .036);
        if (skin_glow != vec3(0.)) {
            // The light comes from inside: most where the skin is torn and dark, and round the edges.
            float torn = 1. - smoothstep(.01, .09, dot(ALBEDO, vec3(.3333)));
            float edge = pow(1. - clamp(dot(NORMAL, VIEW), 0., 1.), 3.);
            float beat = .9 + .1 * sin(TIME * 1.7 + 2. * sin(TIME * .61));
            EMISSION = skin_glow * (.012 + .20 * torn * torn + .07 * edge) * beat;
            ALBEDO *= mix(vec3(1.), skin_glow * 1.6, .45);
        }
        """;

    private static string SurfaceInputs(string tile) => $$"""
        uniform sampler2D height_map : filter_linear_mipmap_anisotropic, {{tile}};
        uniform sampler2D emissive_map : filter_linear_mipmap_anisotropic, {{tile}};
        uniform sampler2D environment_mask : filter_linear_mipmap_anisotropic, {{tile}};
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
        uniform bool use_environment;
        uniform bool use_environment_mask;
        uniform float environment_scale;
        varying vec3 classic_tangent_eye;
        {{FalloutNifSurfaceInputs.ParallaxShaderSource}}
        {{FalloutNifHairShading.ShaderSource}}
        """;

    private const string Parallax = """
        if (use_parallax) {
            vec3 eye = normalize(inverse(MODELVIEW_MATRIX)[3].xyz - VERTEX);
            classic_tangent_eye = normalize(vec3(dot(TANGENT, eye), dot(BINORMAL, eye), dot(NORMAL, eye)));
        }
        """;

    private const string Surface = """
        vec4 base = use_base_map ? texture(base_map, UV) : vec4(1.);
        vec2 material_uv = UV;
        if (use_parallax) {
            material_uv = owned_parallax_uv(UV, texture(height_map, UV).r, classic_tangent_eye);
            base.rgb = texture(base_map, material_uv).rgb;
        }
        base.rgb = min(base.rgb * own_dye, vec3(1.));
        if (use_hair) {
            vec4 layer = use_emissive_map ? texture(emissive_map, UV) : vec4(0.);
            base.rgb = owned_hair_base(base.rgb, layer, hair_tint, use_vertex_color ? COLOR.g : 1.);
        } else if (use_vertex_color) {
            base.rgb *= COLOR.rgb;
        }
        base *= base_factor;
        if (use_vertex_alpha) base.a *= COLOR.a;
        vec4 detail = use_normal_map ? texture(normal_map, material_uv) : vec4(.5,.5,1.,1.);
        """;

    private const string Finish = """
        if (use_environment) {
            float reflectance = use_environment_mask ? texture(environment_mask, UV).r : gloss_mask;
            float metal = clamp(reflectance * environment_scale, 0., .72);
            METALLIC = metal;
            ROUGHNESS = mix(ROUGHNESS, .39, metal);
        }
        if (!use_hair) {
            vec3 glow = use_emissive_map ? linear_color(texture(emissive_map, UV).rgb) : vec3(1.);
            EMISSION = ALBEDO * glow * max(emissive_color * emissive_multiple, vec3(0.));
        }
        """;

    private const string Wind = """
        vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
        float gust = sin(TIME * 1.25 + dot(at.xz,vec2(.72,.57))) + .28 * sin(3.7*TIME+at.x*2.8+at.y);
        vec3 bend = vec3(.035,-.001,.018) * gust * smoothstep(.04, 1.7, at.y);
        VERTEX += inverse(mat3(MODEL_MATRIX)) * bend;
        """;

    private const string Leaf = """
        METALLIC = 0.;
        ROUGHNESS = max(ROUGHNESS, .79);
        SPECULAR = .19;
        BACKLIGHT = ALBEDO * .21;
        """;
}
