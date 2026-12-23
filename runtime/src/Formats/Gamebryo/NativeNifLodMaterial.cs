using System.Text;
using System.Runtime.CompilerServices;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static class NativeNifLodMaterial
{
    internal const string ResourceIdentity = "Owned distant terrain and object lighting";
    private static readonly Dictionary<bool, Shader> Shaders = [];
    private sealed record TextureEntry(WeakReference<Texture2D> Texture, int Bytes);
    private static readonly ConditionalWeakTable<RuntimeLiveContentSource, Dictionary<string, TextureEntry>> Textures = new();

    internal static Material? TryBuild(FalloutNifFile nif, FalloutNifGeometry geometry)
    {
        var properties = geometry.Properties.Where(index => index != -1).Select(nif.ReadObject).ToArray();
        var declaration = properties.OfType<FalloutNifShaderProperty>().SingleOrDefault();
        if (declaration is null || (declaration.ShaderFlags2 & 6) == 0) return null;
        var landscape = (declaration.ShaderFlags2 & 6) == 2;
        if (declaration.ShaderType != 1 ||
            declaration.Controller != -1 ||
            declaration.ExtraData.Any(index => index != -1) || declaration.RefractionStrength != 0 ||
            declaration.RefractionFirePeriod != 0 || geometry.SkinInstance != -1)
            throw new NotSupportedException($"Distant NIF shader {declaration.Block.Index} has an unbound pass declaration.");
        if (nif.ReadObject(declaration.TextureSet) is not FalloutNifShaderTextureSet textures ||
            textures.Textures.Length != 6 ||
            textures.Textures[0].Length == 0)
            throw new NotSupportedException("Distant NIF requires its source diffuse/normal texture pair.");
        // LOD_Landscape/LOD_Building select a separate depth-writing source
        // pass. Their serialized flags do not carry the ordinary material's
        // ZBuffer_Test/Write bits; treating them as ordinary SLS disables depth.
        Shader? compiled; lock (Shaders) if (!Shaders.TryGetValue(landscape, out compiled)) Shaders.Add(landscape, compiled = BuildShader(landscape));
        var material = new ShaderMaterial { Shader = compiled, ResourceName = ResourceIdentity };
        var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("LOD textures require owned data.");
        var cache = Textures.GetOrCreateValue(source);
        long textureBytes = 0;
        Texture2D Texture(string path)
        {
            path = FalloutNifSurfaceInputs.TexturePath(path);
            if (cache.TryGetValue(path, out var retained) && retained.Texture.TryGetTarget(out var existing) && GodotObject.IsInstanceValid(existing))
            { textureBytes += retained.Bytes; return existing; }
            if (!source.TryRead(path, null, out var bytes, out var identity)) throw new FileNotFoundException(path);
            textureBytes += bytes.Length;
            var loaded = NativeDdsTexture.LoadCached(source, bytes, identity, logicalPath: path);
            cache[path] = new(new(loaded), bytes.Length); return loaded;
        }
        material.SetShaderParameter("base_map", Texture(textures.Textures[0]));
        if (textures.Textures[1].Length != 0)
            material.SetShaderParameter("normal_map", Texture(textures.Textures[1]));
        material.SetShaderParameter("use_normal_map", textures.Textures[1].Length != 0);
        material.SetShaderParameter("landscape", landscape);
        material.SetMeta("opennv_nif_shader_flags", declaration.ShaderFlags);
        material.SetMeta("opennv_nif_shader_flags2", declaration.ShaderFlags2);
        material.SetMeta("opennv_source_lod_pass", landscape ? "landscape" : "building");
        material.SetMeta("opennv_lod_texture_bytes", textureBytes);
        material.SetMeta("opennv_source_lighting_parity", "unverified-distance-blend-shadows-and-pixels");
        return material;
    }

    internal static Shader BuildShader(bool landscapePass)
    {
        var code = new StringBuilder($$"""
            shader_type spatial;
            render_mode cull_back, depth_draw_opaque, ambient_light_disabled, specular_disabled;
            uniform sampler2D base_map : filter_linear_mipmap_anisotropic, repeat_disable;
            uniform sampler2D normal_map : filter_linear_mipmap_anisotropic, repeat_disable;
            uniform bool use_normal_map;
            uniform bool landscape;
            uniform bool detail_mask_enabled = false;
            uniform sampler2D detail_mask : filter_nearest, repeat_disable;
            uniform vec4 detail_bounds;
            // Which grains of the picture this tile may draw while it takes over from another, or gives way to one.
            uniform vec2 shown = vec2(0.0, 1.0);
            global uniform vec2 opennv_lod_camera_xz;
            uniform vec2 morph_range = vec2(1e10, 1e11);
            {{NativeNifMaterialEnvironment.ShaderSource}}
            varying vec2 source_world_xz;
            varying float source_fog_factor;
            {{NativeNifPointLighting.ShaderSource}}
            {{RetailVertexFog.ShaderSource}}
            {{NativeExteriorDetailBlend.ShaderSource}}
            void vertex() {
                vec4 world = MODEL_MATRIX * vec4(VERTEX, 1.0);
                if (landscape) {
                    float distance_xz = max(abs(world.x - opennv_lod_camera_xz.x), abs(world.z - opennv_lod_camera_xz.y));
                    float morph = smoothstep(morph_range.x, morph_range.y, distance_xz);
                    VERTEX.y = mix(VERTEX.y, UV2.x, morph);
                }
                source_world_xz = world.xz;
                source_fog_factor = owned_vertex_fog(MODELVIEW_MATRIX * vec4(VERTEX, 1.0),
                    PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units());
            }
            void fragment() {
                float grain = opennv_detail_threshold(FRAGCOORD.xy);
                if (grain < shown.x || grain >= shown.y) discard;
                vec2 detail_uv = (source_world_xz - detail_bounds.xy) / max(detail_bounds.zw - detail_bounds.xy, vec2(0.001));
                if (detail_mask_enabled && all(greaterThanEqual(detail_uv, vec2(0.0))) && all(lessThan(detail_uv, vec2(1.0))) &&
                    texture(detail_mask, detail_uv).r > 0.5 &&
                    opennv_detail_coverage(source_world_xz, landscape) > grain) discard;
                vec4 atlas = texture(base_map, UV);
                // Distant object alpha is a runtime pass state, absent from
                // these NIF properties. Use the FNV LOD Fixes cutout contract
                // (greater than byte 128).
                if (!landscape && atlas.a <= (128.0 / 255.0)) discard;
                vec3 base = atlas.rgb * COLOR.rgb;
                if (use_normal_map) {
                    vec3 decoded = normalize(texture(normal_map, UV).rgb * 2.0 - 1.0);
                    {{(landscapePass ? "NORMAL = normalize((VIEW_MATRIX * vec4(decoded.x, decoded.z, -decoded.y, 0.0)).xyz);" :
                        "NORMAL = normalize(TANGENT * decoded.x + BINORMAL * decoded.y + NORMAL * decoded.z);")}}
                }
                ALBEDO = base;
                EMISSION = base * owned_environment_ambient();
                FOG = vec4(owned_environment_fog_color(), source_fog_factor);
            }
            """);
        RetailLighting.AppendDiffuseLightFunction(code);
        return new Shader { Code = code.ToString() };
    }
}
